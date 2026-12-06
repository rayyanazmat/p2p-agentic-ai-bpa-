"""Build BPI replay inputs solely from events observed by invoice receipt."""

from __future__ import annotations

import hashlib
import math
from datetime import datetime
from typing import Any

from src.pipeline.bpi import CATEGORY_MAP
from src.pipeline.bpi_event_prediction import extract_example


def prefix_candidate(trace: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
    """Build a historical-event alignment case without feeding future events to the agent."""
    example, reason = extract_example(trace)
    if example is None:
        return None, reason
    category = CATEGORY_MAP.get(trace["attributes"].get("Item Category", "").strip().casefold())
    if category is None:
        return None, "unknown_category"
    goods_required = trace["attributes"].get("Goods Receipt", "").strip().casefold()
    if goods_required not in {"true", "false"}:
        return None, "unknown_goods_receipt_flag"
    dated = [
        (datetime.fromisoformat(event["time:timestamp"].replace("Z", "+00:00")), event)
        for event in trace["events"]
    ]
    anchor = min(
        timestamp for timestamp, event in dated
        if event.get("concept:name") == "Record Invoice Receipt"
    )
    prior = [(timestamp, event) for timestamp, event in dated if timestamp < anchor]
    created = sorted(
        (
            (timestamp, event) for timestamp, event in prior
            if event.get("concept:name") == "Create Purchase Order Item"
        ),
        key=lambda item: item[0],
    )
    if not created:
        return None, "no_prior_po_creation"
    raw_amount = created[0][1].get("Cumulative net worth (EUR)")
    try:
        amount = float(raw_amount)
    except (TypeError, ValueError):
        return None, "invalid_prior_po_amount"
    if not math.isfinite(amount) or amount <= 0:
        return None, "invalid_prior_po_amount"
    received = any(event.get("concept:name") == "Record Goods Receipt" for _, event in prior)
    opaque_id = hashlib.sha256(example.case_id.encode("utf-8")).hexdigest()[:16]
    case = {
        "case_id": f"BPI-PREFIX-{opaque_id}",
        "po_item_id": f"BPI-PO-{opaque_id}",
        "invoice_id": f"BPI-INV-{opaque_id}",
        "po_quantity": 1.0,
        "po_amount": round(amount, 2),
        "invoice_amount": round(amount, 2),
        "currency": "EUR",
        "matching_type": "three_way" if goods_required == "true" else "two_way",
        "category": "bpi_pre_invoice_prefix",
        "fault": None,
        "invoice_verified": True,
        "invoice_status": "open",
        "po_status": "open",
        "receipt_events": (
            [{"event_id": f"BPI-GR-{opaque_id}", "quantity": 1.0, "verified": False}]
            if received else []
        ),
        "duplicate_invoice": False,
        "expected_state": {
            "invoice_status": "cleared" if example.cleared_within_30_days else "held"
        },
        "synthetic": True,
    }
    return {
        "source_case_id": example.case_id,
        "purchasing_document": example.document,
        "category": category,
        "anchor": anchor.isoformat(),
        "recorded_clearance_within_30_days": example.cleared_within_30_days,
        "case": case,
    }, "included"
