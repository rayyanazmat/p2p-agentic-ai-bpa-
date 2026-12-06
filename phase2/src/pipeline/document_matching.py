"""Conservative document preflight for an independently authored invoice benchmark."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from typing import Any


_INVOICE_ROW = re.compile(
    r"(?P<description>\S.*?)\s{2,}(?P<quantity>\d+)\s+"
    r"\$(?P<unit>[\d,]+\.\d{2})\s+\$(?P<amount>[\d,]+\.\d{2})\s*"
)
_ORDER_ROW = re.compile(
    r"(?P<description>\S.*?)\s{2,}(?P<quantity>\d+)\s+"
    r"(?P<symbol>[$\u20ac\u00a3])(?P<unit>[\d,]+\.\d{2})\s*"
)
_CURRENCY_SYMBOLS = {"USD": "$", "CAD": "$", "EUR": "\u20ac", "GBP": "\u00a3"}


@dataclass(frozen=True)
class Line:
    description: str
    quantity: int
    unit_price: Decimal


def _single_field(text: str, pattern: str, name: str) -> str:
    matches = re.findall(pattern, text, flags=re.MULTILINE)
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one {name}; found {len(matches)}")
    return matches[0]


def _rows(text: str, invoice: bool, currency: str) -> list[Line]:
    lines = text.splitlines()
    headers = [
        index for index, line in enumerate(lines)
        if line.strip().startswith("Description") and "Qty" in line and "Unit" in line
    ]
    if len(headers) != 1:
        raise ValueError("Expected exactly one line-item table")
    result: list[Line] = []
    for raw in lines[headers[0] + 1:]:
        if not raw.strip():
            break
        match = (_INVOICE_ROW if invoice else _ORDER_ROW).fullmatch(raw.strip())
        if match is None:
            raise ValueError(f"Unrecognized line-item row: {raw!r}")
        quantity = int(match.group("quantity"))
        if quantity <= 0:
            raise ValueError("Line-item quantities must be positive")
        price = Decimal(match.group("unit").replace(",", ""))
        if invoice:
            amount = Decimal(match.group("amount").replace(",", ""))
            if amount != quantity * price:
                raise ValueError("Invoice line amount disagrees with quantity and unit price")
        elif match.group("symbol") != _CURRENCY_SYMBOLS[currency]:
            raise ValueError("Order line currency symbol disagrees with its currency")
        result.append(Line(match.group("description").strip(), quantity, price))
    if not result:
        raise ValueError("Line-item table is empty")
    return result


def inspect_documents(invoice: str, purchase_order: str) -> dict[str, Any]:
    """Derive document checks from source text, independently of benchmark labels."""
    invoice_ref = _single_field(invoice, r"^Your PO reference:\s*(\S+)\s*$", "invoice PO reference")
    order_ref = _single_field(purchase_order, r"^Purchase order no:\s*(\S+)\s*$", "order reference")
    order_currency = _single_field(purchase_order, r"^Currency:\s*([A-Z]{3})\s*$", "order currency")
    if order_currency not in _CURRENCY_SYMBOLS:
        raise ValueError(f"Unsupported order currency: {order_currency}")
    invoice_currency = "CAD" if re.search(r"\bCAD\b", invoice) else "USD"
    invoice_lines = _rows(invoice, invoice=True, currency=invoice_currency)
    order_lines = _rows(purchase_order, invoice=False, currency=order_currency)

    quantities: Counter[tuple[str, Decimal]] = Counter()
    for line in order_lines:
        quantities[(line.description, line.unit_price)] += line.quantity
    invoice_amount = Decimal("0")
    covered_amount = Decimal("0")
    issues: list[str] = []
    if invoice_ref != order_ref:
        issues.append("purchase_order_reference_mismatch")
    if invoice_currency != order_currency:
        issues.append("currency_mismatch")
    for line in invoice_lines:
        key = (line.description, line.unit_price)
        available = quantities[key]
        covered = min(line.quantity, available)
        quantities[key] -= covered
        invoice_amount += line.quantity * line.unit_price
        covered_amount += covered * line.unit_price
        if covered != line.quantity:
            issues.append("missing_line_price_or_quantity")
    return {
        "invoice_po_reference": invoice_ref,
        "order_reference": order_ref,
        "invoice_currency": invoice_currency,
        "order_currency": order_currency,
        "invoice_pre_tax_line_total": str(invoice_amount),
        "order_covered_line_total": str(covered_amount),
        "invoiced_quantity": sum(line.quantity for line in invoice_lines),
        "issues": sorted(set(issues)),
    }


def simulator_case(
    source_id: str,
    checks: dict[str, Any],
    expected_status: str,
    preflight_enabled: bool,
) -> dict[str, Any]:
    """Adapt observed evidence to the simulator; the label is not an input feature."""
    if expected_status not in {"cleared", "held"}:
        raise ValueError(f"Unsupported expected status: {expected_status}")
    opaque_id = hashlib.sha256(source_id.encode("utf-8")).hexdigest()[:16]
    return {
        "case_id": f"EXT-{opaque_id}",
        "po_item_id": f"EXT-PO-{opaque_id}",
        "invoice_id": f"EXT-INV-{opaque_id}",
        "po_quantity": float(checks["invoiced_quantity"]),
        "po_amount": float(checks["order_covered_line_total"]),
        "invoice_amount": float(checks["invoice_pre_tax_line_total"]),
        "currency": checks["invoice_currency"],
        "matching_type": "two_way",
        "category": "independent_document_pair",
        "fault": None,
        "invoice_verified": not checks["issues"] if preflight_enabled else True,
        "invoice_status": "open",
        "po_status": "open",
        "receipt_events": [],
        "duplicate_invoice": False,
        "expected_state": {"invoice_status": expected_status},
        "synthetic": True,
    }
