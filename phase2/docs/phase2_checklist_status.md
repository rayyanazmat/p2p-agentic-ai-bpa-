# Phase 2 checklist status

Reviewed against the Phase 2 assignment checklist on 2026-12-06. “Present” means evidenced in this repository; it does not certify external course acceptance.

| Requirement | Status | Evidence / limitation |
|---|---|---|
| Address all Phase 1 supervisor feedback | Partially evidenced | The README records changes since Phase 1, but no supervisor feedback or response record is included. |
| Complete end-to-end agentic system with logged trajectories | Present, with scope limits | The CLI, simulator, controllers, and representative traces are included. Reported experiments use a deterministic offline planner, not a hosted LLM. |
| Identifiable component for each research gap | Partial | Policy checks, trace-derived replay, and broader evaluation are implemented. The base-paper method is not implemented, and the measured contribution of controls is limited. |
| E1–E6 with fixed splits and no test tuning | Partial | E1–E3 and E5–E6 use the original synthetic fixture; E4 uses fixed BPI test groups also previously used for event forecasting. A separate independent synthetic invoice benchmark has fixed invoice-group development/validation/test splits and evaluates both offline controllers; it is not an LLM or real-invoice evaluation. |
| Same-data, same-metric comparison with the base paper | Not met | E2 is a heuristic P2P comparator, not a reproduction of the selected Declare-translation method. |
| Ablation and failure analysis with representative cases | Partial | E5 contains eight policy/approval/agent variants, each run three times; representative traces are saved. The independent benchmark includes flag-on/off results and four contradictory source-label pairs. The historical BPI replay leaked outcomes; current E4 uses prefix-only assumptions but cannot establish invoice safety. |
| Gap-resolution table in README and paper | Present | Both documents include the table and explicitly report partial results and limitations. |
| Reproduction scripts and `phase2-final` release | Partial | E1–E6 scripts and run instructions are present and the full driver completed on 2026-12-06. There is no GitHub release or remote `phase2-final` tag. The local tag points to old commit `c073492`; it is not the evaluated state. |
| 8–10 page IEEE/ACM paper with required sections | Present as a draft | The current LaTeX source has been compiled into an 8-page IEEE conference PDF with the required section structure. Final group review and Turnitin reports remain external requirements. |
| Professional academic style | Requires group review | The source uses IEEE conference format; group review of the final source and its compiled PDF remains necessary. |
| 25–30 references with DOI/official URL | Structurally met; verification pending | The bibliography contains 30 entries and DOI/URL fields. Group members should verify the final citations against the published sources. |
| Turnitin similarity and AI-writing reports | Not verifiable from this archive | The report PDFs are not present in this workspace. The user reported instructor approval for AI assistance and timely submission; the repository cannot verify the reports or uploaded attachments. |
| Correct filenames and on-time group-head submission | Externally reported; archive incomplete | The user confirmed the author list is complete and reported timely submission. The target-named paper PDF is present; the Turnitin reports are not in this repository copy. |
| Review against Section 10 rubric | Partially evidenced | This repository audit checks the listed requirements; no separate group-review record is included. |

## What is present in `phase2/`

- Current system source, dependencies, `.env.example`, tests, experiment scripts, saved results, logs, and development log.
- Current paper source, bibliography, matching source ZIP, and both `paper.pdf` and the target-named 8-page PDF.
- Turnitin reports and the exact course-upload record are not present in the repository.

## Remaining evidence gaps

- Like-for-like base-paper comparison.
- Independently validated real transaction-level data and labels; the external invoice benchmark is synthetic and includes contradictory labels.
- The new BPI event forecast predicts recorded event occurrence, not agentic clearance/hold decisions.
- Supervisor-feedback evidence and group review record.
- Turnitin reports are not archived here; user reports instructor-approved AI assistance and timely submission.
- A GitHub `phase2-final` release/tag pointing at the evaluated final state. The existing local tag is stale and there is no corresponding GitHub release.
