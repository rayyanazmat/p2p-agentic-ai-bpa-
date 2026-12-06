"""Live demo API tests using isolated instances of the real simulator."""

import asyncio
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.demo.app import app


def test_workspace_pages_support_direct_navigation() -> None:
    with TestClient(app) as client:
        simulation = client.get("/")
        assert simulation.status_code == 200
        for path, name in [
            ("/", "simulation"), ("/overview", "overview"), ("/research", "research"),
            ("/architecture", "architecture"), ("/experiments", "experiments"),
            ("/real-data", "real-data"), ("/evidence", "evidence"),
        ]:
            response = client.get(path)
            assert response.status_code == 200
            assert response.text == simulation.text
            assert f'href="{path}" data-page="{name}"' in response.text
            assert f'id="{name}-page" hidden' in response.text


def test_evidence_links_only_serve_allowlisted_artifacts() -> None:
    from src.demo.app import EVIDENCE_FILES

    with TestClient(app) as client:
        paper = client.get("/evidence-file/phase1-report")
        summary = client.get("/evidence-file/results-summary")
        unknown = client.get("/evidence-file/not-an-artifact")
        for name in EVIDENCE_FILES:
            assert client.get(f"/evidence-file/{name}").status_code == 200
    assert paper.status_code == 200 and paper.content.startswith(b"%PDF")
    assert summary.status_code == 200 and "Phase 2 experiment summary" in summary.text
    assert unknown.status_code == 404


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
    if scenario in {"duplicate", "amount-mismatch", "unverified"}:
        assert result["scenario_source"] == "generated-demo"
        assert [item["rule"] for item in result["policy"]["violations"]] == [rule]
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


def test_stream_reports_actual_decisions_and_tool_operations() -> None:
    with TestClient(app) as client:
        response = client.post("/api/run/stream", json={"scenario": "complete"})
    assert response.status_code == 200
    events = [json.loads(line) for line in response.text.splitlines()]
    assert [event["type"] for event in events[:2]] == ["evidence", "policy"]
    assert any(event.get("action") == "verify_receipts" for event in events)
    assert any(event.get("path", "").endswith("/verify") for event in events)
    assert events[-1]["type"] == "result"
    assert events[-1]["result"]["final_status"] == "cleared"
    assert events[-1]["result"]["audit"]["transitions"]


def test_stream_yields_events_before_workflow_finishes(monkeypatch) -> None:
    import src.demo.app as demo

    release = threading.Event()

    def blocked_run(request, case, emit):
        emit({"type": "evidence", "case_id": case["case_id"]})
        if not release.wait(5):
            raise RuntimeError("Test did not release worker")
        return {"final_status": "cleared"}

    monkeypatch.setattr(demo, "execute_run", blocked_run)

    async def verify() -> None:
        response = demo.stream_run(demo.RunRequest(scenario="complete"))
        try:
            first = await asyncio.wait_for(anext(response.body_iterator), timeout=3)
            assert json.loads(first)["type"] == "evidence"
            assert not release.is_set()
        finally:
            release.set()
        remaining = [json.loads(line) async for line in response.body_iterator]
        assert remaining[-1]["type"] == "result"

    asyncio.run(verify())


def test_stream_reports_execution_failure(monkeypatch, caplog) -> None:
    import src.demo.app as demo

    def failing_run(request, case, emit):
        raise RuntimeError("simulator unavailable")

    monkeypatch.setattr(demo, "execute_run", failing_run)
    with TestClient(app) as client:
        response = client.post("/api/run/stream", json={"scenario": "complete"})
    events = [json.loads(line) for line in response.text.splitlines()]
    assert events == [{"type": "error", "detail": "Simulation failed. Check the server log for details."}]
    assert "simulator unavailable" in caplog.text


def test_stream_distinguishes_gate_interception_from_server_rejection(monkeypatch) -> None:
    import src.demo.app as demo
    from src.agents.react_agent import Decision

    class ClearBackend:
        name = "test-clear"

        def decide(self, context):
            return Decision(action="clear", reason="proposed clear"), 0, 0

    monkeypatch.setattr(demo, "MODEL_PROVIDER", "ollama")
    monkeypatch.setattr(demo, "configured_backend", ClearBackend)
    with TestClient(app) as client:
        gate_on = client.post("/api/run/stream", json={"scenario": "duplicate", "controller": "ollama", "policy_gate": True})
        gate_off = client.post("/api/run/stream", json={"scenario": "duplicate", "controller": "ollama", "policy_gate": False})
    on_events = [json.loads(line) for line in gate_on.text.splitlines()]
    off_events = [json.loads(line) for line in gate_off.text.splitlines()]
    assert any(event["type"] == "gate" for event in on_events)
    assert not any(event.get("path", "").endswith("/clear") for event in on_events)
    assert not any(event["type"] == "gate" for event in off_events)
    assert any(event.get("path", "").endswith("/clear") and event["status_code"] == 409 for event in off_events)
    assert on_events[-1]["result"]["final_status"] == off_events[-1]["result"]["final_status"] == "held"


def test_dashboard_reads_correct_saved_artifacts() -> None:
    results = Path(__file__).resolve().parents[1] / "results"
    e4 = json.loads((results / "E4_gapwise.json").read_text())
    e5 = json.loads((results / "E5_ablation_repeated.json").read_text())
    e6 = json.loads((results / "E6_efficiency.json").read_text())
    with TestClient(app) as client:
        response = client.get("/api/experiments")
    assert response.status_code == 200
    dashboard = response.json()
    assert [item["id"] for item in dashboard["baselines"]] == ["E1", "E2", "E3"]
    assert dashboard["e4"]["agreement"] == e4["results"][0]["recorded_event_agreement"]
    assert dashboard["e4"]["case_count"] == 75
    assert dashboard["e5"]["policy_on_alert_rate"] == e5["variants"]["react_policy_on_approval_on"]["mean_stddev"]["policy_violation_rate"]["mean"]
    assert dashboard["e6"]["react"] == e6["ablation_repeated_metrics"]["react_policy_on_approval_on"]["mean_latency_seconds"]
    assert dashboard["gate_replay"] == {
        "source": "policy_gate_replay_test.json",
        "case_count": 84,
        "interceptions": 11,
        "server_rejections_gate_off": 11,
        "server_rejections_gate_on": 0,
        "changed_final_states": 0,
    }
    assert dashboard["e5"]["variants"] == {
        key: value["mean_stddev"] for key, value in e5["variants"].items()
    }
    independent = json.loads((results / "independent_invoice_test.json").read_text())
    assert [item["agreement"] for item in dashboard["independent"]["results"]] == [
        item["end_state_exact_match"] for item in independent["results"]
    ]
    assert dashboard["independent"]["conflicting_pairs"] == 4
    llm = json.loads((results / "independent_invoice_llm_test.json").read_text())
    runs = llm["result"]["runs"]
    assert dashboard["llm"]["matches"] == sum(run["exact_match"] for run in runs) == 77
    assert dashboard["llm"]["rejected_clearances"] == 11
    assert dashboard["llm"]["model"] == llm["model"]["name"]
    for example in dashboard["llm"]["examples"]:
        original = next(run for run in runs if run["case_id"] == example["case_id"])
        assert example["actions"] == original["agent"]["actions"]
        assert example["tool_calls"] == [
            {"tool": call["tool"], "status_code": call["status_code"]}
            for call in original["audit"]["tool_calls"]
        ]
    assert any(call["status_code"] == 409 for call in dashboard["llm"]["examples"][1]["tool_calls"])


def test_real_data_dashboard_uses_saved_aggregate_results_only() -> None:
    results = Path(__file__).resolve().parents[1] / "results"
    with TestClient(app) as client:
        response = client.get("/api/real-data")
    assert response.status_code == 200
    data = response.json()
    for split in ("development", "validation", "test"):
        filename = f"real_invoice_references_{split}.json"
        saved = json.loads((results / filename).read_text())
        assert data["invoice_splits"][split] == {
            "source": filename,
            "case_count": saved["case_count"],
            "summary": saved["summary"],
        }
    test = data["invoice_splits"]["test"]
    assert test["case_count"] == 245
    assert (test["summary"]["invoice_number"]["exact_when_annotated"], test["summary"]["invoice_number"]["annotated"]) == (110, 237)
    assert (test["summary"]["purchase_order"]["exact_when_annotated"], test["summary"]["purchase_order"]["annotated"]) == (5, 63)
    forecast = json.loads((results / "bpi_observed_event_forecast.json").read_text())["results"]["test"]
    assert data["bpi_forecast"]["prefix"] == forecast["prefix_history_buckets"]
    assert data["bpi_forecast"]["baseline"] == forecast["constant_baseline"]
    assert data["bpi_forecast"]["documents"] == forecast["documents"]
    e4 = json.loads((results / "E4_gapwise.json").read_text())["results"][0]
    assert data["bpi_replay"]["agreement"] == e4["recorded_event_agreement"]
    assert data["bpi_replay"]["case_count"] == e4["case_count"]
    assert "cases" not in test


def test_real_data_dashboard_surfaces_missing_artifacts(monkeypatch) -> None:
    import src.demo.app as demo

    def missing_result(name: str) -> dict:
        raise FileNotFoundError(name)

    monkeypatch.setattr(demo, "saved_result", missing_result)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/api/real-data")
    assert response.status_code == 500
