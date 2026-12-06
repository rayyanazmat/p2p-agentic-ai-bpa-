# Development Log

This log records the main Phase 2 implementation and evaluation iterations. Run-level evidence is stored separately in `results/`; representative agent traces are in `logs/`.

## 2026-11-11 — Evaluation and reporting workflow

### Observation

The repository had a local simulator and baseline controllers, but did not yet provide a compact way to run the required experiment families, summarize benchmark composition, or save reusable result artifacts.

### Changes

- Added result-formatting and ablation-summary helpers.
- Added synthetic-manifest summaries and CLI reporting commands.
- Added separate E1–E6 entry points and an aggregate runner that records each run under `results/`.
- Added representative trajectory export and a machine-readable evidence summary for the research report.

### Effect

The project can run a fixed 100-case synthetic suite and a separate 100-case BPI-derived replay, report the eight E5 configurations, and retain representative traces. The BPI case fields and expected outcomes are reconstructed proxy labels, not invoice ground truth.

## 2026-11-12 — Remove expected-label access and refresh evidence

### Observation

Approval scoring and policy/compensation checks had access to the manifest's expected terminal status. That let evaluation labels influence the decision path and weakened the interpretation of the approval ablation.

### Changes

- Removed expected-status-dependent rules from approval and policy decisions; compensation suggestions now depend on observed case evidence.
- Stripped `expected_state` from the case view passed to agents by both the standard evaluator and the ablation runner. The evaluator reads the label after execution to score the outcome.
- Reran E1–E6 and updated the compact result summary, evidence JSON, and paper source.
- Updated the repository README and ignored the verbose, regenerable E5 case-level trace.

### Effect

The fixed-fixture exact-match, risk-alert, unsafe-mutation, and intervention rates remained unchanged. E5 still showed no aggregate effect from the approval toggle. Local timing measurements varied between runs and are reported as descriptive figures only. The base-paper method remains unreproduced because its Declare-translation task differs from P2P transaction execution.

## 2026-12-06 — Fail-fast provider selection and repeated ablation

### Observation

An explicitly selected OpenAI provider without an API key, or an unknown provider name, silently selected the offline scripted planner. That could make a configured-model run appear successful while actually evaluating a different backend. E5 also reported only one execution per ablation condition.

### Changes

- Made the offline planner require the explicit `P2P_MODEL_PROVIDER=offline` selection.
- Made missing OpenAI credentials and unsupported provider names raise clear errors; retained the existing Ollama configuration path.
- Added regression tests for explicit offline selection and both invalid configurations.
- Repeated all eight E5 policy/approval/agent variants three times on the same frozen 100-case manifest, and saved mean and population-standard-deviation metrics.
- Refreshed E1–E6 outputs and updated the result summary and paper source. The repeated trials are deterministic execution checks, not independent samples or stochastic LLM trials.

### Effect

All repeated E5 outcome metrics were identical across runs: exact match 1.00, unsafe mutation 0.00, and intervention 0.40. The policy alert rate remained 0.40 when enabled and 0.00 when disabled; approval toggling still had no aggregate effect. Runtime measurements varied slightly; their reported SDs describe only local timing variability on the same fixture.

## 2026-12-06 — Synthetic splits and BPI leakage audit

The historical BPI replay sets `invoice_verified` from the eventual clearance event for non-consignment cases. In the 100-case fixture this affects all 75 non-consignment cases, so the existing 1.00 proxy agreement is outcome-contaminated and cannot support a transfer claim. Independent invoice-level evidence and independently established labels are still needed.

Added a new, stratified, disjoint synthetic 200/40/80 train/validation/test fixture and froze it before evaluating the already-developed offline controllers. Both controllers matched 80/80 synthetic test labels, with risk-alert/intervention rates of 0.625 and unsafe-mutation rate 0.00. The splits vary generated case values but share the existing scenario templates; the result does not establish real-world generalization. E1–E6 remain the historical runs.

## 2026-12-06 — Observed BPI event forecast

Added a separate trace-level 30-day clearance-event forecast using the original XES event timestamps and only events before invoice receipt as features. All PO items from the same purchasing document use one hash-assigned split; train-only fitting yields 140,848 train, 30,313 validation, and 30,658 test traces. The test baseline accuracy is 0.6648; the prefix-history model reaches 0.6668 but detects only 248 of 10,277 observed positives. This is a descriptive event forecast, not an evaluation of agentic invoice-safety decisions, a replacement for historical E4, or evidence of cross-organization transfer. Absence of a future event does not imply a hold or rejection.

## 2026-12-06 — Local model development on independent synthetic documents

The local Qwen3.5 0.8B ReAct backend initially agreed with 30/42 source labels on development, with 22 structured-output parsing failures. Ollama's schema-constrained output reduced planner failures to zero, but label agreement remained 30/42 because the model repeatedly requested receipt verification for open two-way invoices. Clarifying the prompt alone did not improve that result.

The revised Ollama schema requests a reason before an action and limits an open two-way invoice to clear or hold, avoiding an unnecessary receipt-verification request without exposing the source label. Development agreement rose to 40/42, with zero planner-format failures. The model still selects between clear and hold; deterministic document preflight and the simulator's guards remain part of the system, so this is not unaided model performance. The source labels include an identical-document contradiction, and a model's generated reason may still be inaccurate. Development trajectories and each preceding iteration are retained; validation and test were run only after this revision was fixed.

The two remaining development disagreements are different: F02-C4 is held although the source expects approval and the model's own reason says the evidence matches; F04-C1 is cleared despite a source HOLD, but its documents are identical to the source-approved F04-C0. The latter is a contradictory-label case, not evidence that the source documents reveal a discrepancy.

With the same fixed setup, the model pipeline agreed with 42/42 validation and 77/84 test labels, with no planner-format failures. The seven test disagreements comprise four contradictory source-label pairs and three source-approved cases held. The simulator rejected 11 model-requested test clearances before the agent held those cases; final-state agreement should not be attributed to the model alone.

## 2026-12-06 — Pre-action policy gate and paired replay

The 11 rejected test requests exposed that the original ReAct policy layer reported risks but did not enforce them before a `clear` tool call. Added an opt-in gate that evaluates retrieved tool observations using the existing policy engine, records the proposed action and violating rules, and holds a case before a violating clear request reaches the simulator. The default remains reporting-only for compatibility with the earlier experiments. The gate uses retrieved snapshots and does not replace simulator-side checks.

To measure the change without drawing a different set of model actions, replayed all 84 saved test proposals with the gate off and on. Gate-off reproduces each original action, final state and rejected-clear count. The gate-on variant intercepts 11 proposed clearances; server rejections fall from 11 to zero, while every final state and 77/84 source-label agreement remain unchanged. The gate was added after those test failures were inspected; this is exploratory retrospective evidence, not a blinded test, a new model run, or evidence of reduced unsafe payments.

A separate fresh gated model run on the 42 development pairs agreed with 40 source labels, intercepted 12 proposed clearances and had zero simulator-rejected clear requests or planner-format failures. Its generated actions and reasons and all final states matched the earlier ungated development execution, where 12 clearance requests were rejected by the server. These are two temperature-zero executions on development data; no claim of stochastic reliability follows.

## 2026-12-06 — Independent real-invoice reference extraction

Added a separate experimental extractor and evaluation using the public INV-CDIP preprocessed real-invoice OCR and independent field annotations. The author's 350-document test set was partitioned by a fixed index hash into 70 development, 35 validation and 245 test documents. The extractor and protocol were committed before validation/test. On development, 38/68 annotated invoice numbers and 2/16 annotated PO references matched exactly after case/punctuation normalization. A development-only variant adding more header patterns did not improve annotated matches and increased predictions on unannotated PO fields, so it was reverted before freezing.

On the held-out 245 documents, invoice numbers matched 110/237 annotated cases (43 incorrect predictions, 84 abstentions); PO references matched 5/63 (17 incorrect, 41 abstentions). The remaining fields lack annotations, not necessarily values. These poor results highlight the need for review and better extraction. The source supplies OCR and no paired PO documents or clearance labels; this separate component is not an end-to-end agent evaluation and was not integrated into payment decisions.

## Current evidence limits

- A prefix-only E4 replaces the leaked historical replay. It selects 75 distinct BPI test documents (25 per eligible two-way/three-way category); consignment has no invoice-receipt anchor. Both controllers agree with subsequent recorded clearance on 26/75 cases. This is event alignment, not invoice safety.
- An independently authored synthetic invoice/PO benchmark evaluates both controllers with grouped development/validation/test splits. The deterministic preflight was fixed before validation/test; on 84 test pairs, agreement is 80/84 enabled versus 56/84 with its verification flag disabled. Four identical test document pairs carry conflicting source labels and remain included.
- The original E1–E6 runs use a deterministic offline planner; the separate local model is not a hosted LLM evaluation.
- Simulator-side state guards remain active in every ablation condition, so the results do not isolate the policy layer's causal effect on unsafe completed transactions.
- No human reviewers participated; intervention rate is an automated signal, not a workload or effectiveness measure.
- The archived historical E4 leaks outcomes. Current E4 uses assumed invoice fields and observed-event targets, and cannot establish transfer or accuracy against real invoice outcomes.
