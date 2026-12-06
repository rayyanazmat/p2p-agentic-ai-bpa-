"""Local web interface for live, isolated synthetic simulator runs."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict

from config import MANIFEST_PATH, MODEL_PROVIDER, OLLAMA_MODEL, ROOT_DIR
from src.agents.heuristic_agent import HeuristicAgent
from src.agents.react_agent import OfflineBackend, ReActAgent, configured_backend
from src.evaluation.local_simulator import isolated_simulator
from src.orchestration.controller import ApprovalController
from src.pipeline.loader import load_manifest
from src.policies.engine import PolicyEngine

STATIC_DIR = Path(__file__).parent / "static"

app = FastAPI(title="P2P Control Room", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

SCENARIOS = {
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
        "description": "A duplicate flag and missing receipt require review.",
        "category": "fault_injected",
        "fault": "duplicate_invoice",
    },
    "amount-mismatch": {
        "title": "Amount mismatch",
        "description": "The amounts differ and the receipt is missing.",
        "category": "fault_injected",
        "fault": "amount_mismatch",
    },
    "unverified": {
        "title": "Unverified invoice",
        "description": "The invoice is unverified and the receipt is missing.",
        "category": "fault_injected",
        "fault": "unverified_invoice",
    },
}


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario: str
    controller: Literal["offline", "heuristic", "ollama"] = "offline"
    policy_gate: bool = True


def scenario_case(scenario_id: str) -> dict[str, Any]:
    """Select the first matching case from the committed synthetic manifest."""
    scenario = SCENARIOS.get(scenario_id)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Unknown demo scenario")
    for case in load_manifest(MANIFEST_PATH):
        if case["category"] == scenario["category"] and case.get("fault") == scenario["fault"]:
            return case
    raise RuntimeError(f"No fixture found for scenario: {scenario_id}")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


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
    return {"case": {key: value for key, value in case.items() if key != "expected_state"}}


@app.post("/api/run")
def run(request: RunRequest) -> dict[str, Any]:
    case = scenario_case(request.scenario)
    if request.controller == "ollama" and MODEL_PROVIDER != "ollama":
        raise HTTPException(
            status_code=400,
            detail="Start the demo with P2P_MODEL_PROVIDER=ollama to use the local model.",
        )
    if request.controller == "heuristic" and request.policy_gate:
        raise HTTPException(status_code=400, detail="The policy gate is only available for ReAct.")

    decision_case = {key: value for key, value in case.items() if key != "expected_state"}
    policy = PolicyEngine.evaluate(decision_case).as_dict()
    recommendation = ApprovalController.decide(decision_case).as_dict()
    with isolated_simulator(ROOT_DIR) as client:
        client.reset([case])
        if request.controller == "heuristic":
            agent = HeuristicAgent(client)
        else:
            backend = OfflineBackend() if request.controller == "offline" else configured_backend()
            agent = ReActAgent(client, backend=backend, enforce_policy=request.policy_gate)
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
    }
