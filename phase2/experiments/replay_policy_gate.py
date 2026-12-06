#!/usr/bin/env python3
"""Exploratory paired replay of the recorded local-model test actions."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments.independent_invoice_evaluation import ARCHIVE_SHA256, load_split
from src.agents.react_agent import Decision, ReActAgent
from src.evaluation.evaluator import Evaluator
from src.evaluation.local_simulator import isolated_simulator
from src.pipeline.document_matching import inspect_documents, simulator_case


class RecordedBackend:
    """Replay the single recorded decision for each previously evaluated case."""

    name = "recorded-local-model-actions"

    def __init__(self, actions: dict[str, Decision]) -> None:
        self.actions = actions

    def decide(self, context: dict[str, Any]) -> tuple[Decision, int, int]:
        return self.actions[context["invoice"]["invoice_id"]], 0, 0


def rejected_clears(run: dict[str, Any]) -> int:
    return sum(
        call["tool"] == "clear_invoice" and call["status_code"] == 409
        for call in run["audit"]["tool_calls"]
    )


def blocked_clears(run: dict[str, Any]) -> int:
    return sum(
        observation.get("policy_gate") == "blocked_clear"
        for observation in run["agent"]["agent_state"]["observations"]
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, default=ROOT / "data/raw/invoice_po_external.zip")
    parser.add_argument(
        "--recorded", type=Path, default=ROOT / "results/independent_invoice_llm_test.json"
    )
    args = parser.parse_args()
    recorded_bytes = args.recorded.read_bytes()
    recorded = json.loads(recorded_bytes)
    if recorded["split"] != "test" or recorded["source_archive_sha256"] != ARCHIVE_SHA256:
        raise ValueError("Recorded results do not match the fixed test dataset")
    adapter_hash = hashlib.sha256(
        (ROOT / "src/pipeline/document_matching.py").read_bytes()
    ).hexdigest()
    if recorded["adapter_sha256"] != adapter_hash:
        raise ValueError("Document adapter differs from the original evaluated adapter")
    rows, _ = load_split(args.archive, "test")
    originals = {run["source_pair_id"]: run for run in recorded["result"]["runs"]}
    if len(originals) != len(rows) or set(originals) != {row["id"] for row in rows}:
        raise ValueError("Recorded runs do not match the test source pairs")
    cases = []
    actions: dict[str, Decision] = {}
    for row in rows:
        expected = {"APPROVE": "cleared", "HOLD": "held"}[row["decision_attendue"]]
        checks = inspect_documents(row["facture"], row["bon_de_commande"])
        case = simulator_case(row["id"], checks, expected, True)
        original = originals[row["id"]]
        recorded_actions = original["agent"]["actions"]
        if (
            original["case_id"] != case["case_id"]
            or original["expected_status"] != expected
            or len(recorded_actions) != 1
            or recorded_actions[0]["action"] not in {"clear", "hold"}
        ):
            raise ValueError(f"Unexpected recorded trajectory for {row['id']}")
        actions[case["invoice_id"]] = Decision(
            action=recorded_actions[0]["action"], reason=recorded_actions[0]["reason"]
        )
        cases.append(case)
    backend = RecordedBackend(actions)
    results = {}
    with isolated_simulator(ROOT) as client:
        evaluator = Evaluator(client)
        for enabled in (False, True):
            name = "gate_on" if enabled else "gate_off"
            result = evaluator.run(
                name, cases,
                lambda active: ReActAgent(active, backend=backend, enforce_policy=enabled),
            )
            for run, row in zip(result["runs"], rows):
                run["source_pair_id"] = row["id"]
            result["rejected_clear_requests"] = sum(rejected_clears(run) for run in result["runs"])
            result["gate_blocked_clear_requests"] = sum(blocked_clears(run) for run in result["runs"])
            results[name] = result
    for run in results["gate_off"]["runs"]:
        original = originals[run["source_pair_id"]]
        if (
            run["actual_status"] != original["actual_status"]
            or run["agent"]["actions"] != original["agent"]["actions"]
            or rejected_clears(run) != rejected_clears(original)
        ):
            raise ValueError(f"Gate-off replay differs from original: {run['source_pair_id']}")
    output = {
        "design": (
            "Exploratory post-hoc paired replay on already inspected test data. "
            "Recorded model actions and reasons are replayed without inference; "
            "the independent simulator guard stays enabled in both variants. "
            "The policy gate was added after the original test failures were inspected. "
            "Not a blinded test, a new model run, or evidence of real-payment safety. "
            "Latency excludes model inference and is not comparable to the original LLM timing."
        ),
        "recorded_result_sha256": hashlib.sha256(recorded_bytes).hexdigest(),
        "source_archive_sha256": ARCHIVE_SHA256,
        "adapter_sha256": adapter_hash,
        "original_agent_sha256": recorded["agent_sha256"],
        "replay_agent_sha256": hashlib.sha256(
            (ROOT / "src/agents/react_agent.py").read_bytes()
        ).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "results": results,
    }
    output_path = ROOT / "results/policy_gate_replay_test.json"
    output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    for name, result in results.items():
        print(
            f"{name}: {result['case_count']} cases, agreement "
            f"{result['end_state_exact_match']:.4f}, "
            f"blocked={result['gate_blocked_clear_requests']}, "
            f"server-rejected={result['rejected_clear_requests']}"
        )
    print(f"Saved {output_path}")


if __name__ == "__main__":
    main()
