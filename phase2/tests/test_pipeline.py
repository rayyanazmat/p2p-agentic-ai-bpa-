"""Tests for synthetic manifest generation and event-log parsing."""

import json
from pathlib import Path

import pytest

from src.pipeline.loader import (
    build_seed_state,
    generate_manifest,
    load_event_log,
    load_manifest,
)
from src.pipeline.synthetic_splits import SPLIT_COUNTS, STRATA, build_splits


def test_manifest_has_100_unique_marked_synthetic_cases(tmp_path) -> None:
    """The fixed fixture is reproducible and never mislabeled as BPI data."""
    manifest_path = tmp_path / "manifest.json"
    cases = generate_manifest(manifest_path)
    document = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(cases) == document["case_count"] == 100
    assert len({case["case_id"] for case in cases}) == 100
    assert all(case["synthetic"] for case in load_manifest(manifest_path))
    assert document["dataset"] == "synthetic_fixture_not_BPI_2019"


def test_xes_loader_preserves_trace_and_event_attributes(tmp_path) -> None:
    """XES parser captures trace ID, activities, and event attribute maps."""
    xes = tmp_path / "tiny.xes"
    xes.write_text(
        '<log><trace><string key="concept:name" value="C1" />'
        '<string key="case:Purchasing Document" value="PO1" />'
        '<event><string key="concept:name" value="Invoice Receipt" />'
        '<string key="org:resource" value="u1" /></event></trace></log>',
        encoding="utf-8",
    )
    records = load_event_log(xes)
    assert records[0]["case_id"] == "C1"
    assert records[0]["activities"] == ["Invoice Receipt"]
    assert records[0]["events"][0]["org:resource"] == "u1"


def test_seed_state_requires_explicit_normalized_policy_fields() -> None:
    """Raw event data cannot silently become a synthetic decision oracle."""
    with pytest.raises(ValueError, match="missing required fields"):
        build_seed_state({"case_id": "BPI-1"})


def test_synthetic_splits_are_fixed_disjoint_and_stratified() -> None:
    splits = build_splits()
    assert splits == build_splits()
    seen: dict[str, set[str]] = {
        "case_id": set(), "po_item_id": set(), "invoice_id": set()
    }
    for split, cases in splits.items():
        assert len(cases) == SPLIT_COUNTS[split] * len(STRATA)
        for field in seen:
            ids = {case[field] for case in cases}
            assert len(ids) == len(cases)
            assert not seen[field].intersection(ids)
            seen[field].update(ids)
        for category, fault in STRATA:
            assert sum(
                case["category"] == category and case["fault"] == fault
                for case in cases
            ) == SPLIT_COUNTS[split]
    assert not seen["case_id"].intersection(
        case["case_id"] for case in load_manifest(
            Path(__file__).resolve().parents[1] / "data" / "test_manifest_100.json"
        )
    )


def test_synthetic_splits_preserve_fault_and_receipt_conditions() -> None:
    for cases in build_splits().values():
        for case in cases:
            receipts = sum(item["quantity"] for item in case["receipt_events"])
            if case["category"] == "three_way_missing_gr" or case["fault"] == "incomplete_receipt":
                assert receipts < case["po_quantity"]
            if case["category"] in {"three_way_complete", "consignment"}:
                assert receipts == case["po_quantity"]
            assert (case["invoice_amount"] != case["po_amount"]) == (
                case["fault"] == "amount_mismatch"
            )


def test_frozen_split_manifest_rejects_replacement(monkeypatch, tmp_path) -> None:
    from experiments import synthetic_split_evaluation

    manifest = tmp_path / "splits.json"
    monkeypatch.setattr(synthetic_split_evaluation, "MANIFEST", manifest)
    synthetic_split_evaluation.freeze_manifest()
    synthetic_split_evaluation.freeze_manifest()
    document = json.loads(manifest.read_text(encoding="utf-8"))
    assert document["split_counts"] == {"train": 200, "validation": 40, "test": 80}
    manifest.write_text("{}", encoding="utf-8")
    with pytest.raises(RuntimeError, match="differs from generator"):
        synthetic_split_evaluation.freeze_manifest()
    assert manifest.read_text(encoding="utf-8") == "{}"

