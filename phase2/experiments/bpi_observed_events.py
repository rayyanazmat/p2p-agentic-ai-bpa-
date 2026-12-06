#!/usr/bin/env python3
"""Evaluate trace-level BPI event forecasting with PO-grouped fixed splits."""

from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import BPI_LOG_PATH
from src.pipeline.bpi_event_prediction import (
    FEATURE_EVENTS, Example, document_split, extract_example, fit_probabilities, score,
)
from src.pipeline.loader import iter_xes

OUTPUT = ROOT / "results" / "bpi_observed_event_forecast.json"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> None:
    if not BPI_LOG_PATH.exists():
        raise FileNotFoundError(f"BPI XES event log is required: {BPI_LOG_PATH}")
    splits: dict[str, list[Example]] = {"train": [], "validation": [], "test": []}
    exclusions: Counter[str] = Counter()
    seen_cases: set[str] = set()
    for trace in iter_xes(BPI_LOG_PATH):
        example, reason = extract_example(trace)
        exclusions[reason] += 1
        if example is None:
            continue
        if example.case_id in seen_cases:
            raise ValueError(f"Duplicate eligible trace ID: {example.case_id}")
        seen_cases.add(example.case_id)
        splits[document_split(example.document)].append(example)

    documents = {name: {row.document for row in rows} for name, rows in splits.items()}
    if any(
        documents[first] & documents[second]
        for first, second in (("train", "validation"), ("train", "test"), ("validation", "test"))
    ):
        raise ValueError("Purchasing documents overlap across splits")
    baseline, buckets = fit_probabilities(splits["train"])
    results = {}
    for name, examples in splits.items():
        baseline_probabilities = [baseline] * len(examples)
        bucket_probabilities = [buckets.get(example.features, 0.5) for example in examples]
        membership = "\n".join(sorted(f"{row.case_id}\t{row.document}" for row in examples))
        results[name] = {
            "documents": len(documents[name]),
            "membership_sha256": hashlib.sha256(membership.encode()).hexdigest(),
            "constant_baseline": score(examples, baseline_probabilities),
            "prefix_history_buckets": score(examples, bucket_probabilities),
        }
    output = {
        "task": "trace-level observed Clear Invoice event within 30 days after first Record Invoice Receipt",
        "source": "BPI Challenge 2019, doi:10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1",
        "source_sha256": file_sha256(BPI_LOG_PATH),
        "anchor_window_utc": "[2018-01-01, 2019-01-01)",
        "eligibility": (
            "Trace has a purchasing document, valid timestamps, a 2018 first invoice receipt, "
            "and no Clear Invoice event at or before that receipt."
        ),
        "label": (
            "1 if the trace records Clear Invoice strictly after the receipt and at most 30 days later; "
            "0 if no such event is recorded. Zero does not mean rejected, held, or unsafe."
        ),
        "feature_cutoff": "Only events strictly earlier than the first invoice receipt.",
        "prefix_features": list(FEATURE_EVENTS),
        "split": "SHA-256 of bpi-event-v1:<purchasing document>; 70/15/15 hash buckets",
        "model": (
            "Predeclared binary-history buckets with Laplace smoothing, fit on train only; "
            "unseen buckets receive probability 0.5. Threshold 0.5; constant train-prevalence baseline."
        ),
        "exclusion_counts": dict(sorted(exclusions.items())),
        "train_bucket_counts": {
            "".join("1" if bit else "0" for bit in features): sum(
                example.features == features for example in splits["train"]
            )
            for features in sorted(buckets)
        },
        "train_bucket_probabilities": {
            "".join("1" if bit else "0" for bit in features): probability
            for features, probability in sorted(buckets.items())
        },
        "results": results,
        "limitations": (
            "This is event-log forecasting at the purchase-order-item trace level, "
            "not the agent's clearance/hold decision, invoice safety, or a base-paper comparison. "
            "A missing event is only absence in this log within the window; incomplete logging, "
            "case truncation, timestamp ties, and multiple invoices per trace can affect interpretation. "
            "The log is from one organization; grouped splits do not establish cross-organization transfer."
        ),
    }
    OUTPUT.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    for name, data in results.items():
        baseline_score = data["constant_baseline"]
        history_score = data["prefix_history_buckets"]
        print(
            f"{name}: {history_score['cases']} cases, {data['documents']} documents; "
            f"baseline accuracy={baseline_score['accuracy']:.4f}, "
            f"history accuracy={history_score['accuracy']:.4f}"
        )
    print(f"Saved observed-event evaluation: {OUTPUT}")


if __name__ == "__main__":
    main()
