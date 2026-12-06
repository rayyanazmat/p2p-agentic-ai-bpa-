# AI4015 Agentic AI Semester Project

This repository is organized by the two course phases. Phase 1 preserves the proposal and initial working baseline; Phase 2 contains the evolved system, experiments, results, and paper materials.

## Repository layout

| Folder | Contents |
|---|---|
| [`phase1/`](phase1/) | Submitted literature review and proposal, editable report source, and the initial technical baseline |
| [`phase2/`](phase2/) | Extended P2P system, E1–E6 experiment scripts and results, tests, development log, and paper source |

Phase 2 builds on the Phase 1 baseline. The Phase 1 snapshot is preserved from commit `b32bceb`; the Phase 2 implementation extends it with policy checks, approval orchestration, safeguards, BPI replay, experiment and ablation tooling, and a paper-ready evidence package.

## Running the project

Run the Phase 1 baseline:

```bash
cd phase1/baseline
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --run-baseline
pytest -q
```

Run and test the Phase 2 implementation:

```bash
cd phase2
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py --validate
pytest -q
```

The Phase 2 README documents the API, configuration, benchmark, experiment reproduction commands, and result caveats.

## Checklist status

The Phase 1 folder contains the A/B report and the initial simulator, baselines, synthetic test manifest, README, and tests required for the technical-foundation deliverable.

The Phase 2 folder contains the evolved source code, E1–E6 scripts and saved results, representative traces, development log, gap-resolution table, 8-page paper source, bibliography, and a source ZIP. Important research limitations are documented, including the absence of a like-for-like base-paper reproduction and the use of reconstructed BPI proxy labels.

The exact target-named final paper PDF and the two Turnitin report PDFs were not found in this repository workspace. The available compiled paper PDF predates the latest LaTeX source edits, so it is clearly identified as a draft rather than the final submitted version. The GitHub archive cannot verify files uploaded separately to the course.

See the [item-by-item Phase 2 checklist review](phase2/docs/phase2_checklist_status.md) for the status and evidence behind these points.
