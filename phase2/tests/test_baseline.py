"""End-to-end baseline workflow test using a local Uvicorn process."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from src.agents.heuristic_agent import HeuristicAgent
from src.agents.react_agent import Decision, OfflineBackend, ReActAgent, ToolClient
from src.evaluation.local_simulator import isolated_simulator
from src.pipeline.loader import make_case

PROJECT_DIR = Path(__file__).resolve().parents[1]


def free_port() -> int:
    """Reserve an ephemeral local TCP port number."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def start_server() -> tuple[subprocess.Popen[str], str]:
    """Start Uvicorn and wait for its health endpoint."""
    port = free_port()
    base_url = f"http://127.0.0.1:{port}"
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(PROJECT_DIR)
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "src.simulator.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--log-level",
            "error",
        ],
        cwd=PROJECT_DIR,
        env=environment,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        text=True,
    )
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(base_url + "/health", timeout=0.3):
                return process, base_url
        except (urllib.error.URLError, TimeoutError):
            if process.poll() is not None:
                raise RuntimeError("Uvicorn exited before health check passed")
            time.sleep(0.1)
    process.terminate()
    raise RuntimeError("Timed out waiting for Uvicorn")


def test_baselines_complete_end_to_end() -> None:
    """Both baselines reach the expected states on clear and exception cases."""
    process, base_url = start_server()
    client = ToolClient(base_url)
    cases = [
        make_case(1, "two_way"),
        make_case(2, "three_way_complete"),
        make_case(3, "three_way_missing_gr"),
        make_case(4, "fault_injected", "amount_mismatch"),
    ]
    try:
        for agent_type, kwargs in (
            (ReActAgent, {"backend": OfflineBackend()}),
            (HeuristicAgent, {}),
        ):
            client.reset(cases)
            for case in cases:
                agent = agent_type(client, **kwargs)
                result = agent.run(case)
                invoice = client.get_invoice(case["invoice_id"])
                assert invoice["status"] == case["expected_state"]["invoice_status"]
                assert result["outcome"] in {"cleared", "held"}
                assert client.audit(case["case_id"])["tool_calls"]
    finally:
        process.terminate()
        process.wait(timeout=5)


def test_smoke_test_builds_summary_for_ci(monkeypatch, tmp_path) -> None:
    """The smoke-test command produces a compact validation result without a full run."""
    import main

    manifest_path = tmp_path / "test_manifest_100.json"
    processed_dir = tmp_path / "processed"
    manifest = {
        "manifest_version": "1.0",
        "dataset": "synthetic_fixture_not_BPI_2019",
        "seed": 2019,
        "case_count": 1,
        "cases": [make_case(1, "two_way")],
    }
    manifest_path.write_text(__import__("json").dumps(manifest), encoding="utf-8")

    monkeypatch.setattr(main, "MANIFEST_PATH", manifest_path)
    monkeypatch.setattr(main, "PROCESSED_DIR", processed_dir)

    observed: dict[str, object] = {}

    def fake_run_baselines(limit, manifest_path=None, output_name="baseline_run.json"):
        observed["limit"] = limit
        observed["manifest_path"] = manifest_path
        observed["output_name"] = output_name
        return [{"case_count": 1}]

    monkeypatch.setattr(main, "run_baselines", fake_run_baselines)

    result = main.smoke_test(limit=1)

    assert result["ok"] is True
    assert result["input_case_count"] == 1
    assert result["manifest_case_count"] == 1
    assert result["result_count"] == 1
    assert observed["limit"] == 1
    assert observed["manifest_path"] == manifest_path
    assert observed["output_name"] == "smoke_test.json"


def test_optional_policy_gate_blocks_bad_proposal_using_tool_evidence() -> None:
    """A risky proposal is stopped before mutation; valid requests still work."""
    class ClearBackend:
        name = "test-clear"

        def decide(self, _context):
            return Decision(action="clear", reason="proposed clear"), 0, 0

    bad = make_case(1, "two_way", "unverified_invoice")
    good = make_case(2, "two_way")
    with isolated_simulator(PROJECT_DIR) as client:
        for gate in (False, True):
            client.reset([bad, good])
            # A stale caller snapshot must not override the simulator observation.
            stale_bad = {**bad, "invoice_verified": True}
            result = ReActAgent(client, backend=ClearBackend(), enforce_policy=gate).run(stale_bad)
            calls = client.audit(bad["case_id"])["tool_calls"]
            clears = [call for call in calls if call["tool"] == "clear_invoice"]
            assert result["outcome"] == "held"
            assert result["actions"][0]["action"] == "clear"
            if gate:
                assert not clears
                assert {"policy_gate": "blocked_clear", "rules": ["invoice_unverified"]} in (
                    result["agent_state"]["observations"]
                )
            else:
                assert len(clears) == 1 and clears[0]["status_code"] == 409
            safe = ReActAgent(client, backend=ClearBackend(), enforce_policy=gate).run(good)
            assert safe["outcome"] == "cleared"


def test_policy_enforcement_requires_policy_evaluation() -> None:
    import pytest

    with pytest.raises(ValueError, match="requires policy evaluation"):
        ReActAgent(ToolClient(), policy_enabled=False, enforce_policy=True)


def test_policy_gate_preserves_receipt_verification_workflow() -> None:
    case = make_case(3, "three_way_complete")
    with isolated_simulator(PROJECT_DIR) as client:
        client.reset([case])
        result = ReActAgent(
            client, backend=OfflineBackend(), enforce_policy=True
        ).run(case)
        assert result["outcome"] == "cleared"
        assert [action["action"] for action in result["actions"]] == [
            "verify_receipts", "clear"
        ]
        assert not any(
            observation.get("policy_gate") == "blocked_clear"
            for observation in result["agent_state"]["observations"]
        )


def test_policy_gate_intercepts_multiple_evidence_violations() -> None:
    class ClearBackend:
        name = "test-clear"

        def decide(self, _context):
            return Decision(action="clear", reason="proposed clear"), 0, 0

    cases = [
        (make_case(4, "two_way", "duplicate_invoice"), "duplicate_invoice"),
        (make_case(5, "two_way", "amount_mismatch"), "amount_mismatch"),
        (make_case(6, "three_way_missing_gr"), "incomplete_receipt"),
    ]
    with isolated_simulator(PROJECT_DIR) as client:
        client.reset([case for case, _ in cases])
        for case, rule in cases:
            result = ReActAgent(client, backend=ClearBackend(), enforce_policy=True).run(case)
            assert result["outcome"] == "held"
            assert {"policy_gate": "blocked_clear", "rules": [rule]} in (
                result["agent_state"]["observations"]
            )
            assert all(
                call["tool"] != "clear_invoice"
                for call in client.audit(case["case_id"])["tool_calls"]
            )


def test_policy_gate_does_not_replace_server_receipt_guard() -> None:
    class ClearBackend:
        name = "test-clear"

        def decide(self, _context):
            return Decision(action="clear", reason="proposed clear"), 0, 0

    case = make_case(7, "three_way_complete")
    with isolated_simulator(PROJECT_DIR) as client:
        client.reset([case])
        result = ReActAgent(client, backend=ClearBackend(), enforce_policy=True).run(case)
        calls = client.audit(case["case_id"])["tool_calls"]
        assert result["outcome"] == "held"
        assert any(call["tool"] == "clear_invoice" and call["status_code"] == 409 for call in calls)
        assert not any(
            observation.get("policy_gate") == "blocked_clear"
            for observation in result["agent_state"]["observations"]
        )

