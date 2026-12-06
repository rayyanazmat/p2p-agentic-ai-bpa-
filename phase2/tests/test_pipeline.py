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
from src.pipeline.bpi_event_prediction import (
    document_split,
    extract_example,
    fit_probabilities,
    score,
)
from src.pipeline.document_matching import inspect_documents, simulator_case
from src.pipeline.bpi_prefix import prefix_candidate
from src.pipeline.invoice_reference_extraction import OCRWord, extract_references


def test_manifest_has_100_unique_marked_synthetic_cases(tmp_path) -> None:
    """The fixed fixture is reproducible and never mislabeled as BPI data."""
    manifest_path = tmp_path / "manifest.json"
    cases = generate_manifest(manifest_path)
    document = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert len(cases) == document["case_count"] == 100
    assert len({case["case_id"] for case in cases}) == 100
    assert all(case["synthetic"] for case in load_manifest(manifest_path))
    assert document["dataset"] == "synthetic_fixture_not_BPI_2019"


def test_ocr_reference_extraction_uses_header_and_nearby_words() -> None:
    words = [
        OCRWord("Invoice", (20, 20, 80, 30)),
        OCRWord("No.", (85, 20, 100, 30)),
        OCRWord("INV-123", (110, 20, 160, 30)),
        OCRWord("Purchase", (20, 80, 80, 90)),
        OCRWord("Order", (85, 80, 120, 90)),
        OCRWord("PO-456", (130, 80, 180, 90)),
    ]
    assert extract_references(words) == {
        "invoice_number": "INV-123",
        "purchase_order": "PO-456",
    }


def test_ocr_reference_extraction_abstains_without_nearby_reference() -> None:
    words = [
        OCRWord("Invoice", (20, 20, 80, 30)),
        OCRWord("2024-01-31", (110, 20, 160, 30)),
        OCRWord("12345", (700, 500, 750, 510)),
    ]
    assert extract_references(words) == {"invoice_number": None, "purchase_order": None}


def test_real_invoice_split_is_fixed_and_document_disjoint() -> None:
    from experiments.real_invoice_references import split_indices

    splits = [split_indices(name) for name in ("development", "validation", "test")]
    assert [len(split) for split in splits] == [70, 35, 245]
    assert len(set().union(*map(set, splits))) == 350
    assert splits[0] == split_indices("development")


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


def test_observed_event_target_uses_only_pre_anchor_features() -> None:
    def event(name: str, day: int) -> dict[str, str]:
        return {
            "concept:name": name,
            "time:timestamp": f"2018-01-{day:02d}T12:00:00Z",
        }

    trace = {
        "case_id": "case-1",
        "attributes": {"Purchasing Document": "po-1"},
        "events": [
            event("Record Goods Receipt", 1),
            event("Record Invoice Receipt", 2),
            event("Record Service Entry Sheet", 3),
            event("Clear Invoice", 20),
        ],
    }
    example, reason = extract_example(trace)
    assert reason == "included"
    assert example is not None
    assert example.features == (True, False, False)
    assert example.cleared_within_30_days
    assert document_split(example.document) == document_split("po-1")

    trace["events"][-1] = {
        "concept:name": "Clear Invoice",
        "time:timestamp": "2018-02-01T12:00:00Z",
    }
    example, _ = extract_example(trace)
    assert example is not None and example.cleared_within_30_days
    trace["events"][-1] = {
        "concept:name": "Clear Invoice",
        "time:timestamp": "2018-02-01T12:00:01Z",
    }
    example, _ = extract_example(trace)
    assert example is not None and not example.cleared_within_30_days
    trace["events"][-1] = event("Clear Invoice", 2)
    assert extract_example(trace) == (None, "clear_at_or_before_invoice")


def test_observed_event_scoring_uses_training_only_and_handles_empty_class() -> None:
    trace = {
        "case_id": "case-1",
        "attributes": {"Purchasing Document": "po-1"},
        "events": [
            {"concept:name": "Record Invoice Receipt", "time:timestamp": "2018-01-02T00:00:00Z"},
            {"concept:name": "Clear Invoice", "time:timestamp": "2018-01-03T00:00:00Z"},
        ],
    }
    example, _ = extract_example(trace)
    assert example is not None
    baseline, buckets = fit_probabilities([example])
    assert baseline == buckets[example.features] == 2 / 3
    metrics = score([example], [baseline])
    assert metrics["tp"] == 1
    assert metrics["sensitivity"] == 1
    assert metrics["specificity"] is None
    with pytest.raises(ValueError, match="training split is empty"):
        fit_probabilities([])


def test_document_preflight_checks_partial_delivery_and_mismatches() -> None:
    invoice = (
        "Your PO reference: PO-12\n"
        "Description    Qty    Unit    Amount\n"
        "Paper            2    $5.00   $10.00\n\n"
    )
    order = (
        "Purchase order no: PO-12\nCurrency: USD\n"
        "Description    Qty    Unit\n"
        "Paper            5    $5.00\n\n"
    )
    checks = inspect_documents(invoice, order)
    assert checks["issues"] == []
    assert checks["invoice_pre_tax_line_total"] == checks["order_covered_line_total"] == "10.00"
    assert "purchase_order_reference_mismatch" in inspect_documents(
        invoice, order.replace("PO-12", "PO-13")
    )["issues"]
    assert "currency_mismatch" in inspect_documents(
        invoice, order.replace("Currency: USD", "Currency: EUR").replace("$5.00", "\u20ac5.00")
    )["issues"]
    assert "missing_line_price_or_quantity" in inspect_documents(
        invoice, order.replace("5    $5.00", "1    $5.00")
    )["issues"]
    assert "missing_line_price_or_quantity" in inspect_documents(
        invoice, order.replace("$5.00", "$4.00")
    )["issues"]
    with pytest.raises(ValueError, match="line amount"):
        inspect_documents(invoice.replace("$10.00", "$11.00"), order)


def test_external_label_is_not_used_to_construct_input_evidence() -> None:
    checks = {
        "invoiced_quantity": 2,
        "order_covered_line_total": "10.00",
        "invoice_pre_tax_line_total": "10.00",
        "invoice_currency": "USD",
        "issues": [],
    }
    cleared = simulator_case("test-id", checks, "cleared", True)
    held = simulator_case("test-id", checks, "held", True)
    assert {k: v for k, v in cleared.items() if k != "expected_state"} == {
        k: v for k, v in held.items() if k != "expected_state"
    }
    checks["issues"] = ["currency_mismatch"]
    assert not simulator_case("test-id", checks, "held", True)["invoice_verified"]
    assert simulator_case("test-id", checks, "held", False)["invoice_verified"]


def test_independent_benchmark_splits_and_conflicting_labels() -> None:
    from experiments.independent_invoice_evaluation import SPLITS, contradictory_labels

    groups = [set(values) for values in SPLITS.values()]
    assert len(set.union(*groups)) == sum(map(len, groups)) == 24
    inputs = [
        {"id": "a", "facture": "invoice", "bon_de_commande": "order", "decision_attendue": "APPROVE"},
        {"id": "b", "facture": "invoice", "bon_de_commande": "order", "decision_attendue": "HOLD"},
        {"id": "c", "facture": "different", "bon_de_commande": "order", "decision_attendue": "HOLD"},
    ]
    assert contradictory_labels(inputs) == [["a", "b"]]


def test_bpi_prefix_inputs_do_not_depend_on_future_clearance_or_receipt() -> None:
    trace = {
        "case_id": "source-1",
        "attributes": {
            "Purchasing Document": "po-1",
            "Item Category": "3-way match, invoice before GR",
            "Goods Receipt": "true",
        },
        "events": [
            {
                "concept:name": "Create Purchase Order Item",
                "time:timestamp": "2018-01-01T12:00:00Z",
                "Cumulative net worth (EUR)": "100.00",
            },
            {"concept:name": "Record Invoice Receipt", "time:timestamp": "2018-01-03T12:00:00Z"},
            {"concept:name": "Clear Invoice", "time:timestamp": "2018-01-10T12:00:00Z"},
        ],
    }
    recorded, reason = prefix_candidate(trace)
    assert reason == "included" and recorded is not None
    assert recorded["case"]["expected_state"]["invoice_status"] == "cleared"
    trace["events"][-1] = {
        "concept:name": "Record Goods Receipt",
        "time:timestamp": "2018-01-10T12:00:00Z",
    }
    no_clearance, reason = prefix_candidate(trace)
    assert reason == "included" and no_clearance is not None
    assert no_clearance["case"]["expected_state"]["invoice_status"] == "held"
    assert {
        key: value for key, value in recorded["case"].items() if key != "expected_state"
    } == {
        key: value for key, value in no_clearance["case"].items() if key != "expected_state"
    }
    assert no_clearance["case"]["receipt_events"] == []

