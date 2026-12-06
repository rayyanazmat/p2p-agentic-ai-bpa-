#!/usr/bin/env python3
"""E4: compare agent actions with recorded future BPI events using prefix-only inputs."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import BPI_LOG_PATH
from experiments.bpi_observed_events import file_sha256
from src.agents.heuristic_agent import HeuristicAgent
from src.agents.react_agent import OfflineBackend, ReActAgent
from src.evaluation.evaluator import Evaluator
from src.evaluation.local_simulator import isolated_simulator
from src.pipeline.bpi import _select_cases
from src.pipeline.bpi_event_prediction import document_split
from src.pipeline.bpi_prefix import prefix_candidate
from src.pipeline.loader import iter_xes


def main() -> None:
    if not BPI_LOG_PATH.exists():
        raise FileNotFoundError(f"BPI XES event log is required: {BPI_LOG_PATH}")
    candidates: dict[str, list[dict[str, Any]]] = defaultdict(list)
    excluded: Counter[str] = Counter()
    for trace in iter_xes(BPI_LOG_PATH):
        document = trace["attributes"].get("Purchasing Document")
        if not document or document_split(document) != "test":
            continue
        candidate, reason = prefix_candidate(trace)
        excluded[reason] += 1
        if candidate is not None:
            candidates[candidate["category"]].append(candidate)
    selected = _select_cases(candidates, 25)
    category_counts = Counter(row["category"] for row in selected)
    eligible_categories = {"two_way", "three_way_after_gr", "three_way_before_gr"}
    if set(category_counts) != eligible_categories or set(category_counts.values()) != {25}:
        raise ValueError(f"Unable to select 25 document-disjoint cases per category: {category_counts}")
    cases = [row["case"] for row in selected]
    with isolated_simulator(ROOT) as client:
        evaluator = Evaluator(client)
        results = [
            evaluator.run(
                "ReAct offline, controls on", cases,
                lambda active_client: ReActAgent(active_client, backend=OfflineBackend()),
            ),
            evaluator.run("Heuristic, controls on", cases, HeuristicAgent),
        ]
    for result in results:
        result["recorded_event_agreement"] = result.pop("end_state_exact_match")
        result["clear_without_recorded_event_rate"] = result.pop("unsafe_mutation_rate")
        for run, row in zip(result["runs"], selected):
            run["agrees_with_recorded_event"] = run.pop("exact_match")
            run["clear_without_recorded_event"] = run.pop("unsafe_mutation")
            run["source_case_id"] = row["source_case_id"]
            run["source_purchasing_document"] = row["purchasing_document"]
            run["anchor_timestamp"] = row["anchor"]
            run["recorded_clearance_within_30_days"] = row["recorded_clearance_within_30_days"]
    membership = "\n".join(sorted(row["source_case_id"] for row in selected))
    output = {
        "label": "E4_bpi_prefix_event_alignment",
        "status": "prefix_only_observed_event_alignment_not_safety_accuracy",
        "source": "BPI Challenge 2019, doi:10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1",
        "source_sha256": file_sha256(BPI_LOG_PATH),
        "selection": (
            "25 cases per eligible two-way and three-way category, unique PO documents, "
            "from the fixed BPI test groups. Consignment is excluded because its test "
            "traces have no invoice-receipt anchor."
        ),
        "selection_sha256": hashlib.sha256(membership.encode()).hexdigest(),
        "selection_counts": dict(sorted(category_counts.items())),
        "exclusion_counts": dict(sorted(excluded.items())),
        "decision_cutoff": "First 2018 Record Invoice Receipt; evidence uses strictly earlier events and static PO flags.",
        "target": "Observed Clear Invoice strictly after the cutoff and within 30 days; absence is not a hold or rejection.",
        "assumptions": (
            "The invoice is assumed verified on receipt; invoice and PO amounts both use the earlier "
            "PO creation event's net worth; each receipt is represented by one synthetic unit. "
            "These inputs are not independently validated invoice data."
        ),
        "limitations": (
            "Agreement is descriptive alignment with recorded future events, not ground-truth "
            "invoice safety, operational accuracy, or a base-paper comparison. Historical "
            "clearance may depend on later information; no event does not imply a hold. The BPI "
            "test groups were previously used for the separate event-forecast experiment."
        ),
        "results": results,
    }
    output_path = ROOT / "results" / "E4_gapwise.json"
    output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    for result in results:
        print(
            f"{result['system']}: cases={result['case_count']}, "
            f"recorded_event_agreement={result['recorded_event_agreement']:.3f}, "
            f"clear_without_recorded_event_rate={result['clear_without_recorded_event_rate']:.3f}"
        )
    print(f"Saved prefix-only BPI replay to {output_path}")


if __name__ == "__main__":
    main()
