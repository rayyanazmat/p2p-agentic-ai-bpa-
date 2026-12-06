#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from experiments._runner import run_and_save

if __name__ == "__main__":
    result = run_and_save(
        "E4_gapwise_bpi_transfer",
        ["main.py", "--run-bpi-baseline", "--cases", "100"],
    )
    result.with_name("E4_gapwise.json").write_text(
        result.read_text(encoding="utf-8").replace(
            '"label": "E4_gapwise_bpi_transfer"',
            '"label": "E4_gapwise_bpi_transfer",\n'
            '  "status": "outcome_leakage_invalid_transfer_test",\n'
            '  "gap": "transfer from synthetic/formal evaluation to procurement traces",\n'
            '  "caveat": "The replay constructs invoice verification from the eventual clearance outcome for non-consignment cases. Its proxy-label agreement is outcome-contaminated and is not evidence of transfer or invoice accuracy."',
        ),
        encoding="utf-8",
    )
    result.unlink()
    print(
        "Saved historical, outcome-contaminated BPI replay to "
        f"{result.with_name('E4_gapwise.json')}"
    )
