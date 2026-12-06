"""Live demo API tests using isolated instances of the real simulator."""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from src.demo.app import app


@pytest.mark.parametrize(
    ("scenario", "expected", "rule"),
    [
        ("complete", "cleared", None),
        ("missing-receipt", "held", "incomplete_receipt"),
        ("duplicate", "held", "duplicate_invoice"),
        ("amount-mismatch", "held", "amount_mismatch"),
        ("unverified", "held", "invoice_unverified"),
    ],
)
def test_demo_runs_real_workflow(scenario: str, expected: str, rule: str | None) -> None:
    with TestClient(app) as client:
        preview = client.get(f"/api/scenarios/{scenario}")
        assert preview.status_code == 200
        assert "expected_state" not in preview.json()["case"]
        response = client.post(
            "/api/run",
            json={"scenario": scenario, "controller": "offline", "policy_gate": True},
        )
    assert response.status_code == 200
    result = response.json()
    assert result["final_status"] == result["expected_status"] == expected
    assert result["agent"]["backend"] == "offline-scripted-react"
    assert result["agent"]["actions"]
    assert result["audit"]["tool_calls"]
    assert any(t["entity"] == "invoice" and t["after"] == expected for t in result["audit"]["transitions"])
    assert (rule in result["agent"]["policy_violations"]) if rule else not result["policy"]["violations"]
    if scenario == "complete":
        assert [a["action"] for a in result["agent"]["actions"]] == ["verify_receipts", "clear"]
        assert any(c["tool"] == "verify_goods_receipts" for c in result["audit"]["tool_calls"])


def test_demo_rejects_invalid_requests_and_supports_heuristic(monkeypatch) -> None:
    import src.demo.app as demo

    monkeypatch.setattr(demo, "MODEL_PROVIDER", "offline")
    with TestClient(app) as client:
        assert client.get("/").status_code == 200
        assert len(client.get("/api/scenarios").json()["scenarios"]) == 6
        assert client.get("/api/scenarios/unknown").status_code == 404
        assert client.post("/api/run", json={"scenario": "unknown"}).status_code == 404
        assert client.post("/api/run", json={"scenario": "complete", "controller": "ollama"}).status_code == 400
        assert client.post("/api/run", json={"scenario": "complete", "controller": "heuristic"}).status_code == 400
        assert client.post("/api/run", json={"scenario": "complete", "controller": "other"}).status_code == 422
        response = client.post(
            "/api/run",
            json={"scenario": "two-way", "controller": "heuristic", "policy_gate": False},
        )
    assert response.status_code == 200
    assert response.json()["agent"]["backend"] == "deterministic-heuristic"
    assert response.json()["final_status"] == "cleared"


def test_concurrent_runs_use_separate_simulators() -> None:
    def run(scenario: str) -> dict:
        with TestClient(app) as client:
            response = client.post("/api/run", json={"scenario": scenario})
            assert response.status_code == 200
            return response.json()

    with ThreadPoolExecutor(max_workers=2) as executor:
        complete, duplicate = list(executor.map(run, ["complete", "duplicate"]))
    assert complete["final_status"] == "cleared"
    assert duplicate["final_status"] == "held"
    assert complete["audit"]["case_id"] == complete["case"]["case_id"]
    assert duplicate["audit"]["case_id"] == duplicate["case"]["case_id"]
