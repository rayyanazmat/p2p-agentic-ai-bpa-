"""Reproducible, stratified splits for a new synthetic evaluation fixture."""

from __future__ import annotations

import random
from typing import Any

from src.pipeline.loader import make_case


SEED = 20261206
SPLIT_COUNTS = {"train": 25, "validation": 5, "test": 10}
STRATA = (
    ("two_way", None),
    ("three_way_complete", None),
    ("three_way_missing_gr", None),
    ("consignment", None),
    ("fault_injected", "amount_mismatch"),
    ("fault_injected", "incomplete_receipt"),
    ("fault_injected", "unverified_invoice"),
    ("fault_injected", "duplicate_invoice"),
)


def build_splits(seed: int = SEED) -> dict[str, list[dict[str, Any]]]:
    """Generate distinct cases in each split, balanced across scenario strata."""
    rng = random.Random(seed)
    splits: dict[str, list[dict[str, Any]]] = {name: [] for name in SPLIT_COUNTS}
    index = 1001
    for category, fault in STRATA:
        cases = []
        for _ in range(sum(SPLIT_COUNTS.values())):
            case = make_case(index, category, fault)
            quantity = float(rng.randint(5, 50))
            amount = rng.randint(20000, 200000) / 100
            case["po_quantity"] = quantity
            case["po_amount"] = amount
            case["invoice_amount"] = round(
                amount + (7.25 if fault == "amount_mismatch" else 0), 2
            )
            for receipt in case["receipt_events"]:
                fraction = receipt["quantity"] / 10.0
                receipt["quantity"] = round(quantity * fraction, 2)
            cases.append(case)
            index += 1
        rng.shuffle(cases)
        offset = 0
        for name, count in SPLIT_COUNTS.items():
            splits[name].extend(cases[offset : offset + count])
            offset += count
    return splits
