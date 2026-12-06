#!/usr/bin/env python3
"""Evaluate the local LLM controller on fixed independent invoice groups."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import (
    AGENT_MAX_TURNS, MODEL_CALL_BUDGET, MODEL_PROVIDER, OLLAMA_BASE_URL,
    OLLAMA_KEEP_ALIVE, OLLAMA_MODEL, OLLAMA_NUM_CTX, OLLAMA_NUM_THREADS,
)
from experiments.independent_invoice_evaluation import (
    ARCHIVE_SHA256, SPLITS, contradictory_labels, load_split, summarize_groups,
)
from src.agents.react_agent import ReActAgent
from src.evaluation.evaluator import Evaluator
from src.evaluation.local_simulator import isolated_simulator
from src.pipeline.document_matching import inspect_documents, simulator_case


def local_model_info(base_url: str, model: str) -> dict[str, str]:
    """Require a loopback Ollama endpoint and record its model digest."""
    parsed = urlparse(base_url)
    if parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("This evaluation requires a local loopback Ollama endpoint")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Credentials are not allowed in the local Ollama URL")
    url = base_url.rstrip("/").removesuffix("/v1") + "/api/tags"
    with urllib.request.urlopen(url, timeout=5) as response:
        models = json.load(response)["models"]
    matches = [item for item in models if item["name"] == model]
    if len(matches) != 1 or not matches[0].get("digest"):
        raise ValueError(f"Local model is unavailable or has no digest: {model}")
    return {"name": matches[0]["name"], "digest": matches[0]["digest"]}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=tuple(SPLITS), required=True)
    parser.add_argument(
        "--archive", type=Path, default=ROOT / "data/raw/invoice_po_external.zip",
    )
    parser.add_argument("--enforce-policy", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.enforce_policy and args.output is None:
        parser.error("--enforce-policy requires --output to preserve the original results")
    original_path = ROOT / "results" / f"independent_invoice_llm_{args.split}.json"
    if args.enforce_policy and args.output.resolve() == original_path.resolve():
        parser.error("--output must not overwrite the original model result")
    if MODEL_PROVIDER != "ollama":
        raise ValueError("Set P2P_MODEL_PROVIDER=ollama for the local LLM evaluation")
    model = local_model_info(OLLAMA_BASE_URL, OLLAMA_MODEL)
    rows, ambiguous = load_split(args.archive, args.split)
    cases = []
    for row in rows:
        checks = inspect_documents(row["facture"], row["bon_de_commande"])
        expected = {"APPROVE": "cleared", "HOLD": "held"}.get(row["decision_attendue"])
        if expected is None:
            raise ValueError(f"Unknown source decision for {row['id']}")
        cases.append(simulator_case(row["id"], checks, expected, True))
    with isolated_simulator(ROOT) as client:
        result = Evaluator(client).run(
            "Local LLM ReAct, document verification on", cases,
            lambda active: ReActAgent(active, enforce_policy=args.enforce_policy),
        )
    for run, row in zip(result["runs"], rows):
        run["source_pair_id"] = row["id"]
        run["source_condition"] = row["condition"]
        run["ambiguous_description"] = row["facture_id"] in ambiguous
    result["agreement_by_source_condition"] = summarize_groups(result["runs"])
    result["planner_failures"] = sum(
        any(item.startswith("Planner failed closed") for item in run["agent"]["policy_violations"])
        for run in result["runs"]
    )
    result["gate_blocked_clear_requests"] = sum(
        observation.get("policy_gate") == "blocked_clear"
        for run in result["runs"]
        for observation in run["agent"]["agent_state"]["observations"]
    )
    result["rejected_clear_requests"] = sum(
        call["tool"] == "clear_invoice" and call["status_code"] == 409
        for run in result["runs"]
        for call in run["audit"]["tool_calls"]
    )
    output = {
        "source": "Think AI First (2026), Invoice against purchase order matching, CC BY 4.0",
        "source_url": "https://think-ai-first.com/datasets/invoice-po-matching-2026-09",
        "source_archive_sha256": ARCHIVE_SHA256,
        "split": args.split,
        "invoice_groups": list(SPLITS[args.split]),
        "split_protocol": "F01-F06 development, F07-F12 validation, F13-F24 test; group by invoice.",
        "model": model,
        "settings": {
            "provider": MODEL_PROVIDER,
            "temperature": 0,
            "max_output_tokens": 128,
            "num_ctx": OLLAMA_NUM_CTX,
            "num_threads": OLLAMA_NUM_THREADS,
            "keep_alive": OLLAMA_KEEP_ALIVE,
            "max_turns": AGENT_MAX_TURNS,
            "model_call_budget": MODEL_CALL_BUDGET,
            "enforce_policy": args.enforce_policy,
        },
        "adapter_sha256": hashlib.sha256(
            (ROOT / "src/pipeline/document_matching.py").read_bytes()
        ).hexdigest(),
        "agent_sha256": hashlib.sha256(
            (ROOT / "src/agents/react_agent.py").read_bytes()
        ).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source_label_conflicts_for_identical_documents": contradictory_labels(rows),
        "limitations": (
            "Synthetic text pairs, not real invoices. Deterministic document preflight supplies "
            "verification and coverage; the model sees simulator fields, not source documents. "
            "A source HOLD disagreement is not proof of unsafe payment. Source labels conflict "
            "for some identical inputs. Timings exclude document parsing and are local only. "
            "One temperature-zero run is not a stochastic reliability study."
        ),
        "result": result,
    }
    output_path = args.output or original_path
    output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(
        f"{args.split}: {result['case_count']} cases, "
        f"source-label agreement {result['end_state_exact_match']:.3f}, "
        f"planner failures {result['planner_failures']}; saved {output_path}"
    )


if __name__ == "__main__":
    main()
