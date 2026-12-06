"""Conservative extraction of invoice and PO references from OCR words."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class OCRWord:
    text: str
    box: tuple[int, int, int, int]


def _key(word: str) -> str:
    return re.sub(r"[^a-z0-9]", "", word.lower())


def _candidate(word: str) -> bool:
    stripped = word.strip(" \t:;,#")
    if not 3 <= len(stripped) <= 30 or not re.search(r"\d", stripped):
        return False
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9./-]*", stripped):
        return False
    if re.fullmatch(r"\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}", stripped):
        return False
    return True


def extract_references(words: list[OCRWord]) -> dict[str, str | None]:
    """Extract references near explicit field headers, or abstain.

    The bounding boxes are normalized to the source benchmark's 0--1000
    coordinate system. No annotations are consumed by this function.
    """
    anchors: dict[str, list[int]] = {"invoice_number": [], "purchase_order": []}
    for index, word in enumerate(words):
        key = _key(word.text)
        next_key = _key(words[index + 1].text) if index + 1 < len(words) else ""
        if key in {"invoice", "invoiceno", "invoicenumber", "invno", "invnumber"}:
            anchors["invoice_number"].append(index)
        if key in {"po", "pono", "ponumber"} or (
            key == "purchase" and next_key == "order"
        ):
            anchors["purchase_order"].append(index)

    result: dict[str, str | None] = {}
    for field, indexes in anchors.items():
        candidates: list[tuple[int, int, str]] = []
        for index in indexes:
            anchor = words[index]
            ax1, ay1, ax2, ay2 = anchor.box
            for position in range(index + 1, min(index + 7, len(words))):
                word = words[position]
                if not _candidate(word.text):
                    continue
                x1, y1, _, y2 = word.box
                same_line = abs((ay1 + ay2) - (y1 + y2)) <= 24 and x1 >= ax1
                below = 0 <= y1 - ay2 <= 45 and abs(x1 - ax1) <= 100
                if same_line or below:
                    distance = abs(x1 - ax2) + abs(y1 - ay1)
                    candidates.append((distance, position, word.text.strip(" \t:;,#")))
        result[field] = min(candidates)[2] if candidates else None
    return result
