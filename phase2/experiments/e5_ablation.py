#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import MANIFEST_PATH
from main import run_ablation_cli
from src.evaluation.reporting import summarize_repeated_metrics


REPETITIONS = 3
METRICS = (
    "exact_match_rate",
    "policy_violation_rate",
    "unsafe_mutation_rate",
    "intervention_rate",
    "mean_latency_seconds",
    "p95_latency_seconds",
    "tool_calls_per_case",
    "token_count",
)


def main() -> None:
    repetitions = [run_ablation_cli(limit=100) for _ in range(REPETITIONS)]
    variant_names = repetitions[0].keys()
    summary = {
        variant: {
            "case_count": repetitions[0][variant]["case_count"],
            "replicate_metrics": [
                {metric: run[variant][metric] for metric in METRICS}
                for run in repetitions
            ],
            "mean_stddev": summarize_repeated_metrics(
                [
                    {metric: run[variant][metric] for metric in METRICS}
                    for run in repetitions
                ],
                METRICS,
            ),
        }
        for variant in variant_names
    }
    output_path = ROOT / "results" / "E5_ablation_repeated.json"
    output_path.write_text(
        json.dumps(
            {
                "label": "E5_ablation_repeated",
                "repetitions": REPETITIONS,
                "case_count": 100,
                "manifest": str(MANIFEST_PATH.relative_to(ROOT)),
                "seed": 2019,
                "backend": "offline-scripted-react-or-deterministic-heuristic",
                "timing_note": (
                    "Outcome metrics are repeated over the same fixed manifest; "
                    "runs are deterministic and are not independent population samples."
                ),
                "variants": summary,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"Saved {REPETITIONS}-run ablation summary to {output_path}")


if __name__ == "__main__":
    main()
