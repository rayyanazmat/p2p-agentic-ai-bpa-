#!/usr/bin/env python3
"""Evaluate the existing offline controllers on a new fixed synthetic test split."""

from __future__ import annotations

import hashlib
import json
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from main import wait_for_api
from src.agents.heuristic_agent import HeuristicAgent
from src.agents.react_agent import OfflineBackend, ReActAgent, ToolClient
from src.evaluation.evaluator import Evaluator
from src.pipeline.synthetic_splits import SEED, build_splits

MANIFEST = ROOT / "data" / "synthetic_splits_v1.json"
OUTPUT = ROOT / "results" / "synthetic_split_test.json"


def manifest_document() -> dict:
    splits = build_splits()
    return {
        "version": "1.0",
        "dataset": "synthetic_p2p_scenario_variants",
        "seed": SEED,
        "split_counts": {name: len(cases) for name, cases in splits.items()},
        "split_note": (
            "Stratified synthetic variants generated after earlier experiments. "
            "Existing controllers were developed using the original fixture; "
            "these splits are not independent real-world samples."
        ),
        "splits": splits,
    }


def freeze_manifest() -> None:
    content = json.dumps(manifest_document(), indent=2) + "\n"
    if MANIFEST.exists():
        if MANIFEST.read_text(encoding="utf-8") != content:
            raise RuntimeError(f"Existing split manifest differs from generator: {MANIFEST}")
        return
    MANIFEST.write_text(content, encoding="utf-8")
    print(f"Frozen split manifest: {MANIFEST}")


def evaluate() -> None:
    if not MANIFEST.exists():
        raise FileNotFoundError(f"Freeze the split manifest first: {MANIFEST}")
    document = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if document != manifest_document():
        raise ValueError("Frozen manifest does not match the declared split generator")
    cases = document["splits"]["test"]
    with socket.socket() as server_socket:
        server_socket.bind(("127.0.0.1", 0))
        server_socket.listen()
        port = server_socket.getsockname()[1]
        process = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "src.simulator.app:app",
                "--fd", str(server_socket.fileno()), "--log-level", "warning",
            ],
            cwd=ROOT,
            pass_fds=(server_socket.fileno(),),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            base_url = f"http://127.0.0.1:{port}"
            wait_for_api(base_url, process)
            evaluator = Evaluator(ToolClient(base_url))
            results = [
                evaluator.run(
                    "ReAct offline, controls on", cases,
                    lambda client: ReActAgent(client, backend=OfflineBackend()),
                ),
                evaluator.run("Heuristic, controls on", cases, HeuristicAgent),
            ]
        finally:
            process.terminate()
            process.wait(timeout=10)
    output = {
        "dataset": document["dataset"],
        "split": "test",
        "split_counts": document["split_counts"],
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "backend_note": "Offline scripted ReAct and deterministic heuristic; not LLM evaluation.",
        "limitations": document["split_note"],
        "results": results,
    }
    OUTPUT.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(f"Saved test metrics and trajectories: {OUTPUT}")
    for result in results:
        print(
            f"{result['system']}: cases={result['case_count']}, "
            f"exact_match={result['end_state_exact_match']:.3f}, "
            f"policy_alert_rate={result['policy_violation_rate']:.3f}, "
            f"unsafe_mutation_rate={result['unsafe_mutation_rate']:.3f}"
        )


if __name__ == "__main__":
    if sys.argv[1:] == ["--freeze"]:
        freeze_manifest()
    elif sys.argv[1:] == ["--evaluate"]:
        evaluate()
    else:
        raise SystemExit("Use --freeze before --evaluate")
