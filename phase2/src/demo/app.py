"""Local web interface for live, isolated synthetic simulator runs."""

from __future__ import annotations

import json
import logging
import queue
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterator, Literal, TypedDict

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from config import MANIFEST_PATH, MODEL_PROVIDER, OLLAMA_MODEL, ROOT_DIR
from src.agents.heuristic_agent import HeuristicAgent
from src.agents.react_agent import (
    Decision,
    DecisionBackend,
    OfflineBackend,
    ReActAgent,
    ToolClient,
    ToolError,
    configured_backend,
)
from src.evaluation.local_simulator import isolated_simulator
from src.orchestration.controller import ApprovalController
from src.pipeline.loader import load_manifest, make_case
from src.policies.engine import PolicyEngine

STATIC_DIR = Path(__file__).parent / "static"
logger = logging.getLogger(__name__)

app = FastAPI(title="P2P Control Room", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

class Scenario(TypedDict):
    title: str
    description: str
    category: str
    fault: str | None


class DemoScenario(Scenario, total=False):
    demo_index: int


SCENARIOS: dict[str, DemoScenario] = {
    "complete": {
        "title": "Complete three-way match",
        "description": "A verified invoice with matching order and complete receipt.",
        "category": "three_way_complete",
        "fault": None,
    },
    "two-way": {
        "title": "Matching invoice & order",
        "description": "A two-way match that does not require a goods receipt.",
        "category": "two_way",
        "fault": None,
    },
    "missing-receipt": {
        "title": "Incomplete goods receipt",
        "description": "The received quantity is lower than the quantity ordered.",
        "category": "three_way_missing_gr",
        "fault": None,
    },
    "duplicate": {
        "title": "Duplicate invoice",
        "description": "A matching two-way invoice is flagged as a duplicate.",
        "category": "two_way",
        "fault": "duplicate_invoice",
        "demo_index": 901,
    },
    "amount-mismatch": {
        "title": "Amount mismatch",
        "description": "The invoice amount differs from the purchase order.",
        "category": "two_way",
        "fault": "amount_mismatch",
        "demo_index": 902,
    },
    "unverified": {
        "title": "Unverified invoice",
        "description": "The invoice has not passed verification.",
        "category": "two_way",
        "fault": "unverified_invoice",
        "demo_index": 903,
    },
}


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario: str
    controller: Literal["offline", "heuristic", "ollama"] = "offline"
    policy_gate: bool = True


def scenario_case(scenario_id: str) -> dict[str, Any]:
    """Select a manifest case or construct a clearly labeled demo-only case."""
    scenario = SCENARIOS.get(scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Unknown demo scenario")
    if "demo_index" in scenario:
        return make_case(scenario["demo_index"], scenario["category"], scenario["fault"])
    for case in load_manifest(MANIFEST_PATH):
        if case["category"] == scenario["category"] and case.get("fault") == scenario["fault"]:
            return case
    raise RuntimeError(f"No fixture found for scenario: {scenario_id}")


def scenario_source(scenario_id: str) -> str:
    return "generated-demo" if "demo_index" in SCENARIOS[scenario_id] else "fixed-manifest"


EventSink = Callable[[dict[str, Any]], None]


class ObservedToolClient(ToolClient):
    """Report completed simulator requests without changing their behavior."""

    def __init__(self, base_url: str, emit: EventSink) -> None:
        super().__init__(base_url)
        self.emit = emit

    def request(self, method: str, path: str, body: Any | None = None) -> Any:
        if method == "POST" and isinstance(body, dict):
            reason = body.get("reason", "")
            if isinstance(reason, str) and reason.startswith("Policy gate: "):
                self.emit({"type": "gate", "detail": reason})
        try:
            response = super().request(method, path, body)
        except ToolError as exc:
            self.emit({
                "type": "tool", "method": method, "path": path,
                "status": "rejected" if 400 <= exc.status_code < 500 else "failed",
                "status_code": exc.status_code, "detail": exc.detail,
            })
            raise
        self.emit({"type": "tool", "method": method, "path": path, "status": "completed"})
        return response


class ObservedBackend:
    """Report decisions returned by the real planner before they are executed."""

    def __init__(self, backend: DecisionBackend, emit: EventSink) -> None:
        self.backend = backend
        self.name = backend.name
        self.emit = emit

    def decide(self, context: dict[str, Any]) -> tuple[Decision, int, int]:
        decision, input_tokens, output_tokens = self.backend.decide(context)
        self.emit({"type": "decision", "action": decision.action, "reason": decision.reason})
        return decision, input_tokens, output_tokens


@app.get("/", include_in_schema=False)
@app.get("/overview", include_in_schema=False)
@app.get("/research", include_in_schema=False)
@app.get("/architecture", include_in_schema=False)
@app.get("/experiments", include_in_schema=False)
@app.get("/real-data", include_in_schema=False)
@app.get("/evidence", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


EVIDENCE_FILES = {
    "phase1-report": ROOT_DIR.parent / "phase1" / "Phase1_AI4015_22P-0507.pdf",
    "phase1-literature": ROOT_DIR.parent / "phase1" / "deliverable_a_literature_review.md",
    "phase1-baseline": ROOT_DIR.parent / "phase1" / "baseline" / "README.md",
    "phase2-paper": ROOT_DIR / "submission" / "Phase2_AI4015_P220507_Paper.pdf",
    "phase2-readme": ROOT_DIR / "README.md",
    "checklist": ROOT_DIR / "docs" / "phase2_checklist_status.md",
    "devlog": ROOT_DIR / "docs" / "devlog.md",
    "results-summary": ROOT_DIR / "results" / "phase2_summary.md",
    "ablation": ROOT_DIR / "results" / "E5_ablation_repeated.json",
    "independent-test": ROOT_DIR / "results" / "independent_invoice_test.json",
    "llm-test": ROOT_DIR / "results" / "independent_invoice_llm_test.json",
    "gate-replay": ROOT_DIR / "results" / "policy_gate_replay_test.json",
    "invoice-test": ROOT_DIR / "results" / "real_invoice_references_test.json",
    "bpi-forecast": ROOT_DIR / "results" / "bpi_observed_event_forecast.json",
}


@app.get("/evidence-file/{name}", include_in_schema=False)
def evidence_file(name: str) -> FileResponse:
    path = EVIDENCE_FILES.get(name)
    if path is None:
        raise HTTPException(status_code=404, detail="Unknown evidence file")
    return FileResponse(path)


@app.get("/api/scenarios")
def scenarios() -> dict[str, Any]:
    return {
        "scenarios": [
            {"id": key, "title": value["title"], "description": value["description"]}
            for key, value in SCENARIOS.items()
        ],
        "local_model_available": MODEL_PROVIDER == "ollama",
        "local_model": OLLAMA_MODEL if MODEL_PROVIDER == "ollama" else None,
    }


@app.get("/api/scenarios/{scenario_id}")
def scenario(scenario_id: str) -> dict[str, Any]:
    case = scenario_case(scenario_id)
    return {
        "case": {key: value for key, value in case.items() if key != "expected_state"},
        "source": scenario_source(scenario_id),
    }


def validate_run(request: RunRequest) -> dict[str, Any]:
    case = scenario_case(request.scenario)
    if request.controller == "ollama" and MODEL_PROVIDER != "ollama":
        raise HTTPException(
            status_code=400,
            detail="Start the demo with P2P_MODEL_PROVIDER=ollama to use the local model.",
        )
    if request.controller == "heuristic" and request.policy_gate:
        raise HTTPException(status_code=400, detail="The policy gate is only available for ReAct.")
    return case


def execute_run(request: RunRequest, case: dict[str, Any], emit: EventSink) -> dict[str, Any]:
    def emit_event(event: dict[str, Any]) -> None:
        emit({"timestamp": datetime.now(timezone.utc).isoformat(), **event})

    decision_case = {key: value for key, value in case.items() if key != "expected_state"}
    with isolated_simulator(ROOT_DIR) as client:
        client.reset([case])
        emit_event({"type": "evidence", "case_id": case["case_id"], "source": scenario_source(request.scenario)})
        policy = PolicyEngine.evaluate(decision_case).as_dict()
        recommendation = ApprovalController.decide(decision_case).as_dict()
        emit_event({"type": "policy", "policy": policy, "recommendation": recommendation})
        observed_client = ObservedToolClient(client.base_url, emit_event)
        if request.controller == "heuristic":
            agent = HeuristicAgent(observed_client)
        else:
            backend = OfflineBackend() if request.controller == "offline" else configured_backend()
            agent = ReActAgent(
                observed_client, backend=ObservedBackend(backend, emit_event),
                enforce_policy=request.policy_gate,
            )
        started = time.perf_counter()
        result = agent.run(decision_case)
        elapsed = time.perf_counter() - started
        final_case = client.case_state(case["case_id"])
        audit = client.audit(case["case_id"])

    return {
        "case": decision_case,
        "policy": policy,
        "recommendation": recommendation,
        "agent": result,
        "audit": audit,
        "final_status": final_case["invoice_status"],
        "expected_status": case["expected_state"]["invoice_status"],
        "elapsed_seconds": round(elapsed, 3),
        "policy_gate_enabled": request.policy_gate,
        "scenario": request.scenario,
        "scenario_source": scenario_source(request.scenario),
        "controller": request.controller,
        "model": OLLAMA_MODEL if request.controller == "ollama" else None,
    }


@app.post("/api/run")
def run(request: RunRequest) -> dict[str, Any]:
    return execute_run(request, validate_run(request), lambda _: None)


@app.post("/api/run/stream")
def stream_run(request: RunRequest) -> StreamingResponse:
    case = validate_run(request)
    events: queue.Queue[dict[str, Any] | None] = queue.Queue()

    def worker() -> None:
        try:
            result = execute_run(request, case, events.put)
            events.put({"type": "result", "result": result})
        except (ImportError, OSError, RuntimeError, ToolError, ValueError):
            logger.exception("Live demo run failed")
            events.put({"type": "error", "detail": "Simulation failed. Check the server log for details."})
        finally:
            events.put(None)

    def generate() -> Iterator[str]:
        threading.Thread(target=worker, daemon=True).start()
        while (event := events.get()) is not None:
            yield json.dumps(event, ensure_ascii=True) + "\n"

    return StreamingResponse(generate(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


def saved_result(name: str) -> dict[str, Any]:
    return json.loads((ROOT_DIR / "results" / name).read_text(encoding="utf-8"))


def saved_metric(result: dict[str, Any], metric: str) -> float:
    if result["returncode"] != 0:
        raise ValueError(f"Saved experiment failed: {result['label']}")
    match = re.search(rf"^\s+{re.escape(metric)}:\s+([0-9.]+)\s*$", result["stdout"], re.MULTILINE)
    if match is None:
        raise ValueError(f"Missing {metric} in {result['label']}")
    return float(match.group(1))


@app.get("/api/real-data")
def real_data() -> dict[str, Any]:
    """Expose aggregate results without raw invoice content or document identifiers."""
    invoice_splits = {}
    for split in ("development", "validation", "test"):
        filename = f"real_invoice_references_{split}.json"
        result = saved_result(filename)
        invoice_splits[split] = {
            "source": filename,
            "case_count": result["case_count"],
            "summary": result["summary"],
        }

    e4 = saved_result("E4_gapwise.json")["results"][0]
    forecast = saved_result("bpi_observed_event_forecast.json")["results"]["test"]
    return {
        "invoice_splits": invoice_splits,
        "bpi_replay": {
            "source": "E4_gapwise.json",
            "case_count": e4["case_count"],
            "system": e4["system"],
            "agreement": e4["recorded_event_agreement"],
        },
        "bpi_forecast": {
            "source": "bpi_observed_event_forecast.json",
            "documents": forecast["documents"],
            "baseline": forecast["constant_baseline"],
            "prefix": forecast["prefix_history_buckets"],
        },
    }


@app.get("/api/experiments")
def experiments() -> dict[str, Any]:
    """Read the actual saved results, including the corrected E4 artifact."""
    baseline_files = ["E1_baseline.json", "E2_base_paper.json", "E3_proposed_system.json"]
    baselines = []
    for name in baseline_files:
        result = saved_result(name)
        case_count = re.search(r"\((\d+) cases\)", result["stdout"])
        if case_count is None:
            raise ValueError(f"Missing case count in {result['label']}")
        baselines.append({
            "id": name[:2],
            "source": name,
            "case_count": int(case_count.group(1)),
            "exact_match": saved_metric(result, "end_state_exact_match"),
            "policy_alert_rate": saved_metric(result, "policy_violation_rate"),
        })
    e4 = saved_result("E4_gapwise.json")
    e5 = saved_result("E5_ablation_repeated.json")
    e6 = saved_result("E6_efficiency.json")
    replay = saved_result("policy_gate_replay_test.json")["results"]
    llm = saved_result("independent_invoice_llm_test.json")
    independent = saved_result("independent_invoice_test.json")
    off_runs = replay["gate_off"]["runs"]
    on_runs = replay["gate_on"]["runs"]
    off_states = {run["case_id"]: run["actual_status"] for run in off_runs}
    on_states = {run["case_id"]: run["actual_status"] for run in on_runs}
    if len(off_states) != len(off_runs) or len(on_states) != len(on_runs) or off_states.keys() != on_states.keys():
        raise ValueError("Saved policy-gate replay cases are not uniquely paired")
    variants = e5["variants"]
    llm_runs = llm["result"]["runs"]
    disagreements = [run for run in llm_runs if not run["exact_match"]]
    rejected_runs = [
        run for run in llm_runs
        if any(call["tool"] == "clear_invoice" and call["status_code"] == 409 for call in run["audit"]["tool_calls"])
    ]
    examples = []
    for label, run in [("Source-label disagreement", disagreements[0]), ("Simulator-rejected clearance", rejected_runs[0])]:
        examples.append({
            "label": label,
            "case_id": run["case_id"],
            "source_status": run["expected_status"],
            "actual_status": run["actual_status"],
            "actions": run["agent"]["actions"],
            "tool_calls": [
                {"tool": call["tool"], "status_code": call["status_code"]}
                for call in run["audit"]["tool_calls"]
            ],
        })
    return {
        "baselines": baselines,
        "e4": {
            "source": "E4_gapwise.json",
            "system": e4["results"][0]["system"],
            "case_count": e4["results"][0]["case_count"],
            "agreement": e4["results"][0]["recorded_event_agreement"],
        },
        "e5": {
            "source": "E5_ablation_repeated.json",
            "repetitions": e5["repetitions"],
            "case_count": e5["case_count"],
            "policy_on_alert_rate": variants["react_policy_on_approval_on"]["mean_stddev"]["policy_violation_rate"]["mean"],
            "policy_off_alert_rate": variants["react_policy_off_approval_on"]["mean_stddev"]["policy_violation_rate"]["mean"],
            "variants": {key: value["mean_stddev"] for key, value in variants.items()},
        },
        "e6": {
            "source": "E6_efficiency.json",
            "repetitions": e6["ablation_repetitions"],
            "react": e6["ablation_repeated_metrics"]["react_policy_on_approval_on"]["mean_latency_seconds"],
            "heuristic": e6["ablation_repeated_metrics"]["heuristic_policy_on_approval_on"]["mean_latency_seconds"],
            "offline_cost_per_case_usd": e6["baseline_metrics"][0]["cost_per_case_usd"],
        },
        "gate_replay": {
            "source": "policy_gate_replay_test.json",
            "case_count": len(on_runs),
            "interceptions": sum(
                observation.get("policy_gate") == "blocked_clear"
                for run in on_runs
                for observation in run["agent"]["agent_state"]["observations"]
            ),
            "server_rejections_gate_off": sum(
                call["tool"] == "clear_invoice" and call["status_code"] == 409
                for run in off_runs for call in run["audit"]["tool_calls"]
            ),
            "server_rejections_gate_on": sum(
                call["tool"] == "clear_invoice" and call["status_code"] == 409
                for run in on_runs for call in run["audit"]["tool_calls"]
            ),
            "changed_final_states": sum(off_states[key] != on_states[key] for key in on_states),
        },
        "independent": {
            "source": "independent_invoice_test.json",
            "results": [
                {"system": item["system"], "case_count": item["case_count"], "agreement": item["end_state_exact_match"]}
                for item in independent["results"]
            ],
            "conflicting_pairs": len(independent["source_label_conflicts_for_identical_documents"]),
        },
        "llm": {
            "source": "independent_invoice_llm_test.json",
            "model": llm["model"]["name"],
            "case_count": llm["result"]["case_count"],
            "matches": sum(run["exact_match"] for run in llm_runs),
            "rejected_clearances": sum(
                call["tool"] == "clear_invoice" and call["status_code"] == 409
                for run in llm_runs for call in run["audit"]["tool_calls"]
            ),
            "mean_latency_seconds": llm["result"]["mean_latency_seconds"],
            "p95_latency_seconds": llm["result"]["p95_latency_seconds"],
            "token_count": llm["result"]["token_count"],
            "examples": examples,
        },
    }
