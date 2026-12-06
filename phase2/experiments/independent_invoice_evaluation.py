#!/usr/bin/env python3
"""Evaluate the agent on independently authored synthetic invoice/PO pairs."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agents.heuristic_agent import HeuristicAgent
from src.agents.react_agent import OfflineBackend, ReActAgent
from src.evaluation.evaluator import Evaluator
from src.evaluation.local_simulator import isolated_simulator
from src.pipeline.document_matching import inspect_documents, simulator_case

ARCHIVE_SHA256 = "559ce436f28746c1baaa4974eef404da61046ed7e9e3ebdd2bb8272b4824c314"
ARCHIVE_DIRECTORY = "2026-09-invoice-po-matching"
SPLITS = {
    "development": tuple(f"F{i:02d}" for i in range(1, 7)),
    "validation": tuple(f"F{i:02d}" for i in range(7, 13)),
    "test": tuple(f"F{i:02d}" for i in range(13, 25)),
}


def load_split(archive: Path, split: str) -> tuple[list[dict[str, Any]], set[str]]:
    """Verify the published archive before reading the specified invoice groups."""
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    if digest != ARCHIVE_SHA256:
        raise ValueError(f"Dataset checksum mismatch: {digest}")
    with zipfile.ZipFile(archive) as source:
        document = json.loads(source.read(f"{ARCHIVE_DIRECTORY}/paires.json"))
        ambiguous = set(json.loads(source.read(
            f"{ARCHIVE_DIRECTORY}/factures-a-description-dupliquee.json"
        )))
    if document["nombre_de_paires"] != 168 or len(document["paires"]) != 168:
        raise ValueError("Unexpected number of published invoice pairs")
    selected = [row for row in document["paires"] if row["facture_id"] in SPLITS[split]]
    if len(selected) != len(SPLITS[split]) * 7:
        raise ValueError(f"Unexpected number of pairs for split {split}")
    if {row["facture_id"] for row in selected} != set(SPLITS[split]):
        raise ValueError(f"Missing invoice groups in split {split}")
    if len({row["id"] for row in selected}) != len(selected):
        raise ValueError(f"Duplicate pair identifiers in split {split}")
    for invoice in SPLITS[split]:
        if {row["condition"] for row in selected if row["facture_id"] == invoice} != {
            f"C{index}" for index in range(7)
        }:
            raise ValueError(f"Missing or duplicate conditions for invoice {invoice}")
    return selected, ambiguous


def summarize_groups(runs: list[dict[str, Any]]) -> dict[str, dict[str, int | float]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for run in runs:
        grouped[run["source_condition"]].append(run)
    return {
        condition: {
            "cases": len(items),
            "matched": sum(run["exact_match"] for run in items),
            "agreement": sum(run["exact_match"] for run in items) / len(items),
        }
        for condition, items in sorted(grouped.items())
    }


def contradictory_labels(rows: list[dict[str, Any]]) -> list[list[str]]:
    """Report identical input pairs with conflicting source labels without relabeling."""
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(row["facture"], row["bon_de_commande"])].append(row)
    return [
        sorted(row["id"] for row in group)
        for group in grouped.values()
        if len({row["decision_attendue"] for row in group}) > 1
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=tuple(SPLITS), required=True)
    parser.add_argument(
        "--archive", type=Path, default=ROOT / "data" / "raw" / "invoice_po_external.zip",
    )
    args = parser.parse_args()
    rows, ambiguous = load_split(args.archive, args.split)
    prepared = []
    for row in rows:
        try:
            checks = inspect_documents(row["facture"], row["bon_de_commande"])
        except ValueError as exc:
            raise ValueError(f"Cannot parse source pair {row['id']}: {exc}") from exc
        expected = {"APPROVE": "cleared", "HOLD": "held"}.get(row["decision_attendue"])
        if expected is None:
            raise ValueError(f"Unknown source decision for {row['id']}")
        prepared.append((row, checks, expected))

    configurations = (
        ("react", True), ("react", False), ("heuristic", True), ("heuristic", False)
    )
    results = []
    with isolated_simulator(ROOT) as client:
        evaluator = Evaluator(client)
        for agent, enabled in configurations:
            cases = [
                simulator_case(row["id"], checks, expected, enabled)
                for row, checks, expected in prepared
            ]
            factory = (
                (lambda active_client: ReActAgent(active_client, backend=OfflineBackend()))
                if agent == "react" else HeuristicAgent
            )
            result = evaluator.run(f"{agent}, document verification {enabled}", cases, factory)
            for run, (row, checks, _) in zip(result["runs"], prepared):
                run["source_pair_id"] = row["id"]
                run["source_condition"] = row["condition"]
                run["ambiguous_description"] = row["facture_id"] in ambiguous
                run["document_checks"] = checks
            result["agreement_by_source_condition"] = summarize_groups(result["runs"])
            unambiguous = [run for run in result["runs"] if not run["ambiguous_description"]]
            result["unambiguous_cases"] = len(unambiguous)
            result["unambiguous_matches"] = sum(run["exact_match"] for run in unambiguous)
            results.append(result)
    output = {
        "source": "Think AI First (2026), Invoice against purchase order matching, CC BY 4.0",
        "source_url": "https://think-ai-first.com/datasets/invoice-po-matching-2026-09",
        "source_archive_sha256": ARCHIVE_SHA256,
        "split": args.split,
        "invoice_groups": list(SPLITS[args.split]),
        "split_protocol": "F01-F06 development, F07-F12 validation, F13-F24 test; group by invoice.",
        "adapter_sha256": hashlib.sha256(
            (ROOT / "src/pipeline/document_matching.py").read_bytes()
        ).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_label_conflicts_for_identical_documents": contradictory_labels(rows),
        "limitations": (
            "Independently authored synthetic documents, not real invoices. The deterministic "
            "document preflight is part of the evaluated pipeline; it is not an LLM. Labels "
            "come from the source and may conflict. Matching is pre-tax and assumes $ means USD "
            "unless the invoice explicitly says CAD. Clearing against a source HOLD label is a "
            "benchmark disagreement, not proof of an unsafe real-world payment. The flag-off "
            "variant retains document-derived coverage amounts. Timings exclude document parsing."
        ),
        "results": results,
    }
    output_path = ROOT / "results" / f"independent_invoice_{args.split}.json"
    output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    for result in results:
        print(
            f"{result['system']}: cases={result['case_count']}, "
            f"agreement={result['end_state_exact_match']:.3f}, "
            f"clear_against_source_hold={result['unsafe_mutation_rate']:.3f}"
        )
    print(f"Source label conflicts: {output['source_label_conflicts_for_identical_documents']}")
    print(f"Saved independent benchmark: {output_path}")


if __name__ == "__main__":
    main()
