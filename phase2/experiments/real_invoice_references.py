#!/usr/bin/env python3
"""Evaluate OCR reference extraction on independently annotated real invoices."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.pipeline.invoice_reference_extraction import OCRWord, extract_references

SOURCE_COMMIT = "2ea73faee09c782a426e848842c350d29f674c3c"
HASHES = {
    "inv_cdip_test.txt": "e9410b0915008bfc6447b7de8611aa4dc0ffee288a7729a7a32f01a59c310fea",
    "inv_cdip_test_box.txt": "e024148f212a70becaf3b0795f61f21e2a4b47218c53a0348f9294d7deed811d",
    "inv_cdip_test_image.txt": "be3414c95ce89a058caa791308ba3b0b5984d99381242161f2d44728a9bb0a3b",
    "inv_cdip_test_labels.txt": "81955b1cddf05f267d0eba552981b54f7b844d8bbcfa45947c0e2bcc9abc6590",
}
FIELDS = ("invoice_number", "purchase_order")


def blocks(path: Path) -> list[list[str]]:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != HASHES[path.name]:
        raise ValueError(f"Dataset checksum mismatch: {path.name}: {digest}")
    return [block.splitlines() for block in data.decode("utf-8").strip().split("\n\n")]


def split_indices(split: str) -> list[int]:
    ranked = sorted(
        range(350),
        key=lambda index: hashlib.sha256(f"inv-cdip-v1:{index}".encode()).digest(),
    )
    return {
        "development": ranked[:70],
        "validation": ranked[70:105],
        "test": ranked[105:],
    }[split]


def normalize_reference(value: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", value.upper())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--split", choices=("development", "validation", "test"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data = {name: blocks(args.data_dir / name) for name in HASHES}
    if any(len(part) != 350 for part in data.values()):
        raise ValueError("Expected 350 aligned source documents")
    tokens = data["inv_cdip_test.txt"]
    boxes = data["inv_cdip_test_box.txt"]
    images = data["inv_cdip_test_image.txt"]
    labels = data["inv_cdip_test_labels.txt"]
    results = []
    for index in split_indices(args.split):
        if not (len(tokens[index]) == len(boxes[index]) == len(images[index])):
            raise ValueError(f"Token count mismatch in document {index}")
        annotated = [line.split("\t") for line in labels[index]]
        if any(len(row) != 7 for row in annotated):
            raise ValueError(f"Malformed annotation in document {index}")
        words = []
        document_id = None
        for token_line, box_line, image_line in zip(tokens[index], boxes[index], images[index]):
            token_parts = token_line.split("\t")
            box_parts = box_line.split("\t")
            image_parts = image_line.split("\t")
            if (
                len(token_parts) != 2 or len(box_parts) != 2 or len(image_parts) != 4
                or token_parts[0] != box_parts[0] or token_parts[0] != image_parts[0]
            ):
                raise ValueError(f"Token alignment mismatch in document {index}")
            if document_id is None:
                document_id = image_parts[3]
            elif document_id != image_parts[3]:
                raise ValueError(f"Multiple document IDs in document {index}")
            coordinates = tuple(int(value) for value in box_parts[1].split())
            if len(coordinates) != 4:
                raise ValueError(f"Invalid bounding box in document {index}")
            words.append(OCRWord(
                token_parts[0], (coordinates[0], coordinates[1], coordinates[2], coordinates[3])
            ))
        if not document_id or any(row[6] != document_id for row in annotated):
            raise ValueError(f"Annotation alignment mismatch in document {index}")
        gold = {row[2]: row[0] for row in annotated if row[2] in FIELDS}
        if len(gold) != sum(row[2] in FIELDS for row in annotated):
            raise ValueError(f"Duplicate field annotations in document {index}")
        predicted = extract_references(words)
        field_results = {}
        for field in FIELDS:
            target = gold.get(field)
            prediction = predicted[field]
            if target is not None and not normalize_reference(target):
                raise ValueError(f"Empty annotated {field} in document {index}")
            field_results[field] = {
                "annotated": target is not None,
                "predicted": prediction is not None,
                "exact": (
                    normalize_reference(prediction) == normalize_reference(target)
                    if prediction is not None and target is not None else False
                ),
            }
        results.append({"case_index": index, "fields": field_results})
    summary = {}
    for field in FIELDS:
        rows = [item["fields"][field] for item in results]
        annotated = [item for item in rows if item["annotated"]]
        summary[field] = {
            "annotated": len(annotated),
            "predicted_when_annotated": sum(item["predicted"] for item in annotated),
            "exact_when_annotated": sum(item["exact"] for item in annotated),
            "predicted_when_unannotated": sum(
                item["predicted"] for item in rows if not item["annotated"]
            ),
            "unannotated": len(rows) - len(annotated),
        }
    output = {
        "dataset": "INV-CDIP, real historical invoice OCR, Salesforce; CC BY-NC 4.0",
        "source_url": "https://github.com/salesforce/fieldExtractor",
        "source_commit": SOURCE_COMMIT,
        "source_hashes": HASHES,
        "split": args.split,
        "split_protocol": "SHA-256 ranking of original document index: 70 development, 35 validation, 245 test.",
        "extractor_sha256": hashlib.sha256(
            (ROOT / "src/pipeline/invoice_reference_extraction.py").read_bytes()
        ).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "limitations": (
            "Independent human field annotations on historical real invoice OCR, not purchase "
            "orders, clearance labels, or the end-to-end agent. Unannotated fields are unknown, "
            "not necessarily absent. Exact comparison ignores case and punctuation. This study "
            "does not measure OCR, invoice matching, payment safety, or organizational transfer. "
            "Split groups documents, not suppliers. No raw text, values, boxes or source IDs are saved."
        ),
        "case_count": len(results),
        "summary": summary,
        "cases": results,
    }
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"split": args.split, "cases": len(results), "summary": summary}, indent=2))


if __name__ == "__main__":
    main()
