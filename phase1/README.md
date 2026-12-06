# Phase 1 — Proposal and Technical Baseline

This folder preserves the Phase 1 deliverables and the technical baseline that Phase 2 builds upon.

## Deliverables

- [Submitted literature review and proposal (PDF)](Phase1_AI4015_22P-0507.pdf)
- [Combined report source (HTML)](Phase1_AI4015_22P-0507.html)
- [Literature review source (Markdown)](deliverable_a_literature_review.md)

The original proposal is included in the combined report. The later Phase 2-updated proposal draft is not represented as the original Phase 1 submission.

## Phase 1 report

The report PDF and HTML above are the current Phase 1 versions. They use a restrained academic serif layout, consistent headings, readable tables, and clean page breaks; the architecture and comparison flows are rendered as diagrams. The work plan aligns with the listed author, and the comparison and safety hypotheses are clarified. Rebuild in place with [`build_phase1_report.py`](build_phase1_report.py) (requires LibreOffice). Repository updates do not change the copy previously submitted through the course portal; the original versions remain available in Git history.

## Baseline code

[`baseline/`](baseline/) is a snapshot of the initial technical foundation from commit `b32bceb` in the repository history. It contains the deterministic P2P simulator, initial heuristic and ReAct-style baselines, synthetic test manifest, README, and tests. Phase 2's evolved implementation is in [`../phase2/`](../phase2/).

Run the baseline from this directory:

```bash
cd phase1/baseline
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --run-baseline
pytest -q
```

The baseline defaults to a deterministic offline backend and synthetic cases. It does not require credentials or the optional BPI event log.
