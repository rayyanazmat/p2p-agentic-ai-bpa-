"""Observed trace-event forecasting without reconstructed invoice labels."""

from __future__ import annotations

import hashlib
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any


START = datetime(2018, 1, 1, tzinfo=timezone.utc)
END = datetime(2019, 1, 1, tzinfo=timezone.utc)
HORIZON = timedelta(days=30)
FEATURE_EVENTS = (
    "Record Goods Receipt",
    "Record Service Entry Sheet",
    "Set Payment Block",
)


@dataclass(frozen=True)
class Example:
    case_id: str
    document: str
    features: tuple[bool, bool, bool]
    cleared_within_30_days: bool


def document_split(document: str) -> str:
    """Assign all items from a purchasing document to the same fixed split."""
    digest = hashlib.sha256(f"bpi-event-v1:{document}".encode()).digest()
    bucket = int.from_bytes(digest[:8], "big") % 10000
    if bucket < 7000:
        return "train"
    if bucket < 8500:
        return "validation"
    return "test"


def extract_example(trace: dict[str, Any]) -> tuple[Example | None, str]:
    """Build a trace-level label from events strictly after the first invoice receipt."""
    document = trace["attributes"].get("Purchasing Document")
    if not document:
        return None, "missing_document"
    events: list[tuple[datetime, str]] = []
    for event in trace["events"]:
        raw_timestamp = event.get("time:timestamp")
        if not raw_timestamp:
            return None, "missing_timestamp"
        try:
            timestamp = datetime.fromisoformat(raw_timestamp.replace("Z", "+00:00"))
        except ValueError:
            return None, "invalid_timestamp"
        if timestamp.utcoffset() is None:
            return None, "invalid_timestamp"
        events.append((timestamp, event.get("concept:name", "")))
    invoices = [timestamp for timestamp, name in events if name == "Record Invoice Receipt"]
    if not invoices:
        return None, "no_invoice_receipt"
    anchor = min(invoices)
    if not START <= anchor < END:
        return None, "invoice_outside_2018"
    if any(timestamp <= anchor and name == "Clear Invoice" for timestamp, name in events):
        return None, "clear_at_or_before_invoice"
    earlier = {name for timestamp, name in events if timestamp < anchor}
    features = tuple(name in earlier for name in FEATURE_EVENTS)
    label = any(
        anchor < timestamp <= anchor + HORIZON and name == "Clear Invoice"
        for timestamp, name in events
    )
    return Example(
        trace["case_id"], document,
        (features[0], features[1], features[2]), label,
    ), "included"


def fit_probabilities(examples: list[Example]) -> tuple[float, dict[tuple[bool, ...], float]]:
    """Fit a constant baseline and predeclared Laplace-smoothed history buckets."""
    if not examples:
        raise ValueError("The training split is empty")
    positive = sum(example.cleared_within_30_days for example in examples)
    buckets: dict[tuple[bool, ...], list[int]] = defaultdict(list)
    for example in examples:
        buckets[example.features].append(int(example.cleared_within_30_days))
    overall = (positive + 1) / (len(examples) + 2)
    return overall, {
        key: (sum(labels) + 1) / (len(labels) + 2)
        for key, labels in buckets.items()
    }


def score(examples: list[Example], probabilities: list[float]) -> dict[str, Any]:
    """Evaluate observed event predictions; zero-denominator rates are undefined."""
    if not examples or len(examples) != len(probabilities):
        raise ValueError("Scores require a nonempty split and one probability per case")
    counts: Counter[str] = Counter()
    loss = 0.0
    brier = 0.0
    for example, probability in zip(examples, probabilities):
        if not 0 < probability < 1:
            raise ValueError("Predicted probabilities must be strictly between zero and one")
        actual = example.cleared_within_30_days
        predicted = probability >= 0.5
        outcome = "tp" if predicted else "fn"
        if not actual:
            outcome = "fp" if predicted else "tn"
        counts[outcome] += 1
        loss -= math.log(probability if actual else 1 - probability)
        brier += (probability - int(actual)) ** 2
    tp, tn, fp, fn = (counts[key] for key in ("tp", "tn", "fp", "fn"))
    return {
        "cases": len(examples),
        "observed_clear_within_30_days": tp + fn,
        "no_clear_event_observed_within_30_days": tn + fp,
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
        "accuracy": (tp + tn) / len(examples),
        "sensitivity": tp / (tp + fn) if tp + fn else None,
        "specificity": tn / (tn + fp) if tn + fp else None,
        "brier_score": brier / len(examples),
        "log_loss": loss / len(examples),
    }
