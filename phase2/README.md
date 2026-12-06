# Policy-Grounded Agentic Control for Purchase-to-Pay Automation

AI4015 Agentic Artificial Intelligence · Phase 2 project

This repository contains a locally runnable purchase-to-pay (P2P) workflow simulator, two baseline controllers, policy and approval components, experiment scripts, fixed evaluation manifests, saved results, a development log, and the source of the accompanying research paper.

The study examines how explicit policy checks and review controls affect invoice-state correctness, visibility of policy-risk evidence, and execution effort in a controlled P2P workflow. The original E1–E6 results use a deterministic offline backend; a separate evaluation uses a local language model. The project does **not** connect to an ERP, initiate payments, or demonstrate a production deployment.

Run the commands below from this `phase2/` directory.

## Project at a glance

| Item | Description |
|---|---|
| Business process | Purchase-to-pay invoice processing with purchase-order, invoice, and goods-receipt checks |
| Environment | Local FastAPI simulator with server-side transition preconditions and audit history |
| Controllers | Structured ReAct-style planner and deterministic heuristic workflow |
| Primary benchmark | Fixed 100-case synthetic manifest, seed 2019 |
| BPI replay | 75 document-disjoint test cases; prefix-only inputs compared with recorded future events, not invoice-safety labels |
| Independent invoice benchmark | 84 independently authored synthetic test pairs across 12 invoice groups; source labels contain four contradictory pairs |
| Real invoice reference extraction | 245 held-out historical invoice OCR documents with independently annotated fields; a separate component study, not agentic matching |
| Observed BPI event forecast | Separate, leakage-controlled event-log task using document-grouped train/validation/test splits; not an agent or invoice-safety evaluation |
| Main experiments | E1 baseline, E2 domain comparator, E3 proposed configuration, E4 prefix replay, E5 factorial ablation, E6 efficiency and reliability |
| Additional synthetic splits | 200 train, 40 validation, 80 test cases across eight synthetic scenario strata |
| Default model backend | Offline deterministic planner; this is not an LLM evaluation |
| Main result | All E5 configurations reached 1.00 exact match on the original synthetic fixture; the policy detector surfaced risk in 40/100 cases while simulator guards remained active |
| Reproduction summary | [`results/phase2_summary.md`](results/phase2_summary.md) |
| Repeated ablation metrics | [`results/E5_ablation_repeated.json`](results/E5_ablation_repeated.json) |
| Machine-readable evidence | [`results/phase2_evidence.json`](results/phase2_evidence.json) |

## Phase 1 submission

The submitted Phase 1 literature review and proposal are archived as the original PDF and its HTML source:

- [Phase 1 report (PDF)](../phase1/Phase1_AI4015_22P-0507.pdf)
- [Phase 1 report source (HTML)](../phase1/Phase1_AI4015_22P-0507.html)
- [Phase 1 baseline snapshot](../phase1/baseline/)

## Research question and motivation

P2P automation changes financial workflow state. A wrong invoice clearance can create financial, compliance, or audit risk even when the agent's action appears plausible. The study asks:

> How do explicit policy checks and review controls affect end-state correctness, policy-risk visibility, and execution cost in a simulated P2P workflow?

The Phase 1 base paper selected for the course is Fionda, Ielo, and Ricca's 2025 IJCAI study of language-model translation of Declare process constraints and symbolic semantic checking. That work addresses a different task from executing procurement transactions. This repository does not implement its Declare-translation method. Experiment E2 is transparently labeled a **heuristic domain comparator**, not a reproduction of the base paper. A like-for-like E2 remains open work and the results below must not be presented as a comparison against the base paper.

The [base paper](https://doi.org/10.24963/ijcai.2025/501) describes 180 satisfiable Declare specifications across 12 constraint/activity combinations, two model translations per specification, Jaccard constraint similarity, unbounded semantic checks with aaltaf, and trace similarity through length 10 using answer-set model counting. E2 instead evaluates terminal invoice states on 100 P2P cases. The paper says its data, prompts and code are in supplementary material, but those materials were not found on the proceedings page or in the PDF attachments. Recreating different specifications or prompts would be a new approximation, not the requested same-data reproduction. A valid comparison still requires the original materials or an explicitly approved comparable protocol and implementation.

The project evaluates three related research motivations:

1. **Policy and safety controls:** a workflow should expose evidence problems and prevent state changes that violate invoice, purchase-order, or receipt checks.
2. **Transfer to procurement traces:** process-level evidence should be explored in a procurement-related trace setting, while separating source-observed events from fields reconstructed to make transaction replay possible.
3. **Evaluation beyond correctness:** exact final-state match alone does not describe alerts, interventions, unsafe mutations, audit traces, tool use, latency, or model-token estimates.

These motivations are addressed only partially by the current experiments. In particular, the simulator enforces its own clearance invariants in every ablation condition, BPI labels are proxies, and the approval toggle had no aggregate effect in E5.

### Questions evaluated by the implemented experiments

| Question | Experiment evidence | What the current evidence can answer |
|---|---|---|
| Does an enabled evidence policy layer make risky fixture cases visible while preserving terminal-state agreement? | E1 versus E3 and the policy toggle in E5 | The detector flags 40/100 synthetic cases when enabled; exact match remains 1.00. This demonstrates alerting on constructed evidence, not a reduction in real unsafe transactions. |
| Does the workflow behave similarly on procurement-derived process traces? | Prefix-only E4 on 75 BPI test cases | Both controllers agree with recorded 30-day event occurrence on 26/75 cases. This is not invoice-safety accuracy or proof of transfer. |
| Do policy and approval toggles independently change outcome, risk, or intervention metrics? | Eight-condition E5 factorial ablation | Policy toggling changes alerts; approval toggling changes none of the reported aggregates in this deterministic fixture. Simulator guards remain active, limiting causal attribution. |

These are questions evaluated by the implemented runs, not preregistered hypotheses or evidence of deployment effectiveness.

## Changes since Phase 1

Phase 2 retained the purchase-to-pay scope and local baseline while extending it into an executable evaluation system. The work added:

- a deterministic mock procurement API for purchase orders, invoices, receipts, holds, approvals, and audit history;
- a bounded structured-action ReAct loop alongside the original deterministic heuristic controller;
- policy checks and risk-based approval recommendations with separate policy and approval switches for ablation;
- an optional pre-action policy gate that holds a proposed clearance when retrieved evidence violates a policy rule; the original runs retain the reporting-only default;
- simulator-side enforcement of invoice verification, duplicate-invoice, amount-match, and receipt-completeness preconditions;
- failure handling for invalid planner output, rejected mutations, and eligible retry/reconciliation cases;
- explicit model-provider validation so missing credentials and unknown providers fail visibly instead of silently selecting the offline planner;
- fixed synthetic and trace-derived manifests, E1–E6 experiment scripts, result aggregation, and representative trace export;
- three repeated runs of each E5 ablation variant, with mean and population-standard-deviation metrics on the same fixed manifest;
- explicit offline, OpenAI-compatible, and local Ollama backends, including a separate local-model evaluation;
- a LaTeX paper source and a compact evidence report linked to saved experiment artifacts.

These changes do not amount to a like-for-like implementation of the Phase 1 base paper. The selected paper studies natural-language translation of Declare constraints and formal semantic checking; the current implementation instead evaluates P2P state transitions.

## What was built

### End-to-end workflow

The runnable workflow connects fixed cases to a local simulator, invokes a selected controller, records tool calls and state transitions, and evaluates final invoice state. The evaluator resets the simulator before each run. It passes agents a case view with `expected_state` removed; the evaluator uses that label only after the agent finishes to calculate outcome metrics.

```mermaid
flowchart TD
    M[Fixed synthetic or BPI-derived manifest] --> E[Evaluation harness]
    E -->|seed simulator| S[FastAPI P2P simulator]
    E -->|case view without expected label| A[ReAct or heuristic controller]
    A --> P[Policy engine and approval controller]
    P -->|read and mutation tools| S
    S -->|precondition checks, state and audit events| A
    S -->|final state and trace| E
    E --> R[Metrics and saved JSON evidence]
```

The simulator is the final authority on accepted transitions. A risk alert, a rejected tool call, and a completed unsafe mutation are distinct events. The evaluation reports these separately. In the current fixtures, the server-side checks reject unsafe clearances, so a zero unsafe-mutation rate does not establish that the policy or approval layer alone prevented those actions.

### Components

| Path | Responsibility |
|---|---|
| `main.py` | CLI for validation, simulator startup, manifest generation, baseline runs, and reports |
| `src/simulator/` | FastAPI endpoints, request schemas, in-memory procurement state, state-transition checks, and audit records |
| `src/agents/react_agent.py` | Bounded structured-action loop, tool client, offline/OpenAI-compatible/Ollama backends, retries for eligible calls, and fail-closed handling |
| `src/agents/heuristic_agent.py` | Deterministic branch-based comparator using invoice, PO, and receipt evidence |
| `src/policies/engine.py` | Explicit checks for invoice verification, duplicate evidence, amount mismatch, and insufficient receipt quantity |
| `src/orchestration/controller.py` | Evidence-based risk score and approve/review/hold recommendation |
| `src/safeguards/compensation.py` | Builds evidence-based compensation suggestions for risky or inconsistent states; this module is not independently evaluated as an agent action in the saved E1–E6 runs |
| `src/pipeline/` | Synthetic case manifest utilities and BPI XES/CSV profiling and replay-manifest construction |
| `src/evaluation/` | Paired evaluation, outcome metrics, ablation execution, and result formatting |
| `experiments/` | Reproduction entry points for E1–E6 and representative-trace export |
| `docs/devlog.md` | Concise record of implementation iterations, observed limitations, changes, and measured effects |
| `data/test_manifest_100.json` | Frozen primary synthetic fixture used by the saved results |
| `logs/` | Selected successful and policy-risk trajectories with tool and transition records |
| `results/` | Compact experiment outputs, evidence summary, and detailed phase summary |
| `submission/paper.tex`, `submission/references.bib` | Current paper source and bibliography |
| `tests/` | Deterministic component and workflow tests |

### Simulator API

The local API models purchase orders, invoices, receipt evidence, holds, and audit history. Start it with `python main.py --serve`; the interactive schema is available at `http://127.0.0.1:8000/docs`.

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/purchase-orders/{po_item_id}` | Read PO amount, quantity, matching type, and status |
| `GET` | `/invoices/{invoice_id}` | Read invoice amount, verification, duplicate flag, and status |
| `GET` | `/goods-receipts/{po_item_id}` | Read receipt events and verified quantity |
| `POST` | `/goods-receipts/{po_item_id}/verify` | Verify complete receipt evidence (idempotent) |
| `POST` | `/invoices/{invoice_id}/clear` | Simulate invoice clearance after server-side precondition checks |
| `POST` | `/cases/{case_id}/hold` | Place a case on hold for review |
| `POST` | `/cases/{case_id}/approval` | Record an approval decision |
| `GET` | `/cases/{case_id}/audit` | Read tool-call and transition history |

No endpoint connects to an external ERP or sends a payment.

## Data and benchmark design

### Synthetic manifest

The main evaluation uses the committed 100-case manifest generated with seed `2019`. It contains 20 cases in each of five strata:

| Scenario stratum | Cases | Constructed expected outcome |
|---|---:|---|
| Two-way matching | 20 | Cleared |
| Complete three-way matching | 20 | Cleared |
| Three-way matching with missing receipt | 20 | Held |
| Consignment | 20 | Cleared |
| Fault-injected evidence | 20 | Held |

The fixture contains 60 cases labeled cleared and 40 labeled held. The fault-injected group includes five amount mismatches, five duplicate invoices, five incomplete receipts, and five unverified invoices. These are deliberate scenario counts, not estimates of procurement fault prevalence.

### BPI Challenge 2019 replay

E4 now uses 75 cases from distinct purchasing documents in fixed BPI test groups, 25 each for two-way and the two three-way categories. Consignment test traces have no invoice-receipt anchor and are excluded. Inputs use static PO flags and events strictly before the first 2018 invoice receipt: the invoice is assumed verified, both amounts use the earlier PO-creation net worth, and any earlier receipt is represented by one synthetic unit. Neither amounts nor verification are independent invoice evidence.

Both controllers agree with whether a clearance was recorded in the subsequent 30 days on 26/75 cases; 46/75 ended cleared with no recorded event in that window. Missing events do not imply a hold or unsafe payment, and later events may depend on later information. These are descriptive event-alignment measures, not invoice-decision accuracy. The BPI test groups were previously used in the separate event-forecast experiment.

The [historical replay](results/E4_legacy_outcome_leaked.json) remains archived: for all 75 non-consignment cases it derives invoice verification from eventual clearance, contaminating its 1.00 proxy agreement. Do not use it as transfer evidence. The raw XES is excluded from Git.

### Independently authored invoice/PO benchmark

[Think AI First's invoice/PO dataset](https://think-ai-first.com/datasets/invoice-po-matching-2026-09) (2026, CC BY 4.0) provides 168 generated text pairs, not real invoices. Invoice groups F01–F06 were used for development, F07–F12 for validation, and F13–F24 for testing. The deterministic document preflight was frozen before validation and test; it compares references, currencies, line descriptions, quantities and unit prices and supplies verification to the simulator. Source labels and condition IDs are not supplied to the agent.

On 84 test pairs from 12 invoice groups, each offline controller agreed with the independently authored labels on **80/84** pairs with preflight enabled versus **56/84** with its verification flag disabled. Four test document pairs have identical inputs with contradictory APPROVE/HOLD source labels: F16-C0/C1, F20-C0/C1, F22-C0/C1, and F23-C0/C1. Labels were neither changed nor excluded. A clearance against a source HOLD is a benchmark disagreement, not proof of unsafe payment. The flag-off ablation retains document-derived coverage amounts, timings exclude parsing, and the adapter assumes pre-tax matching and `$` means USD unless CAD is explicit. No OCR, real transaction validation, or LLM evaluation is implied. See [test results](results/independent_invoice_test.json), including trajectories, source conflicts and code hashes.

### Local language-model evaluation

The same fixed invoice groups were evaluated using local `qwen3.5:0.8b` (digest `de63045f29755d4721c09d54c9b45c2dadb644f4fd7d604d4cac90d96049971c`). The deterministic document preflight supplies simulator fields, and an action schema restricts open two-way invoices to clear or hold. These are parts of the evaluated pipeline; the model does not read document text. The schema and prompt were revised using development cases only, then held fixed for validation and test.

| Split | Agreement with source labels | Planner-format failures |
|---|---:|---:|
| Development | 40/42 | 0 |
| Validation | 42/42 | 0 |
| Test | 77/84 | 0 |

On test, **11 attempted clearances were rejected by simulator guards** before the agent held the case. Four of the seven source-label disagreements involve the contradictory document pairs noted above; the other three are source-approved cases held by the model. In F13-C0, for example, the model chose hold even though its reason stated the invoice matched. This is a pipeline evaluation, not unaided model accuracy or evidence of real payment safety. Test mean latency was 5.901 seconds per case and p95 was 8.190 seconds locally, excluding document parsing; one run at temperature zero cannot measure stochastic reliability. The previously evaluated test split was not blinded to the project. Full trajectories, model digest, code hashes and per-condition outcomes are in [`results/independent_invoice_llm_test.json`](results/independent_invoice_llm_test.json).

### Exploratory pre-action policy gate

After inspecting the original test failures, we added an opt-in ReAct policy gate. On a proposed `clear`, it evaluates the latest PO, invoice and receipt observations using the existing policy rules; if any rule fails, it logs the proposed action and violated rules and holds the case without sending a clearance request. The simulator remains the final authority: the gate uses snapshots and does not cover every server precondition, including receipt verification. It is not suitable for real payments. The original E1–E6 and local-model results used reporting only; the new gate is disabled by default.

An exploratory paired replay applies the **same 84 recorded model actions and reasons**, with no new model inference, to gate-off and gate-on variants. Gate-off reproduces the original outcome, action and rejection count for each case. With the gate off, the simulator rejected 11 clear requests; with it on, the gate intercepted those 11 before the server and none was rejected by the server. All 84 final states were unchanged; both variants agreed with 77/84 source labels. All 11 blocks involved an unverified invoice; three also had amount mismatches. The gate was introduced **after** these test failures were inspected, so this is not a blinded test or evidence of reduced unsafe completed transactions. Source labels remain contradictory, and replay latency excludes model inference. See [`results/policy_gate_replay_test.json`](results/policy_gate_replay_test.json) for the paired trajectories and hashes.

In a separate fresh local-model run on the 42 development pairs, the gated pipeline matched 40/42 source labels, intercepted 12 clear requests and had no simulator-rejected clear requests or planner-format failures. The generated actions and reasons and all final states matched the earlier ungated development run; the latter had 12 server-rejected clear requests. Both were single temperature-zero runs on development data, not a stochastic reliability study or independent test. See [`results/independent_invoice_llm_policy_gate_development.json`](results/independent_invoice_llm_policy_gate_development.json).

### Real-invoice OCR reference extraction

The [INV-CDIP dataset](https://github.com/salesforce/inv-cdip), from Gao et al. ([DOI](https://doi.org/10.18653/v1/2022.spanlp-1.4)), contains independently annotated historical real invoices. We use the authors' [preprocessed OCR test set](https://github.com/salesforce/fieldExtractor/tree/2ea73faee09c782a426e848842c350d29f674c3c/datasets), not their trained model. The dataset is CC BY-NC 4.0; the underlying documents have separate rights. The source test set of 350 invoices is partitioned deterministically by document into 70 development, 35 validation and 245 test documents; suppliers are not disjoint. The simple header-and-layout extractor was frozen after development, before validation and test.

On the 245 test documents, the extractor returned an exact normalized invoice number for **110/237 annotated invoices** (153 predictions: 110 correct and 43 incorrect; 84 abstentions). It returned an exact purchase-order reference for **5/63 annotated invoices** (22 predictions: 5 correct and 17 incorrect; 41 abstentions). The remaining documents lack the corresponding annotation; they are not presumed to lack the field and are excluded from these denominators. Exact matching ignores case and punctuation. [Full sanitized results](results/real_invoice_references_test.json) retain per-document correctness and provenance, but no original text, field values, or document IDs.

This is a **standalone experimental reference extractor**, not the existing invoice/PO preflight or a test of the agent's clearance decisions. The supplied OCR, not OCR generation, is evaluated. The data contain no paired purchase-order documents or independently adjudicated hold/clear labels. These weak results do not support operational use or real-world matching safety, and the extractor is not enabled in the agent.

### New synthetic split evaluation

The separately frozen [`data/synthetic_splits_v1.json`](data/synthetic_splits_v1.json) contains 200 train, 40 validation, and 80 test cases, stratified across eight scenario types. Case, PO, and invoice IDs are disjoint between splits and from the original 100-case fixture. The split was generated after the earlier evaluation, before running this new test; the existing rule-based controllers were not trained or tuned on these new splits. They were, however, developed using the original fixture and the same scenario templates. The train and validation subsets are reserved for future development; no training was performed.

On the 80-case test split, the offline ReAct and heuristic controllers each obtained 1.00 exact match, 0.625 risk-alert rate, and 0.00 unsafe-mutation rate. See [`results/synthetic_split_test.json`](results/synthetic_split_test.json) for all test trajectories and the manifest hash. These generated variants test consistency on new synthetic cases, not independent organizations, new scenario families, production invoices, or LLM generalization. The original synthetic E1–E3 and E5–E6 results do not use these splits.

Dataset record: [BPI Challenge 2019, 4TU.ResearchData](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), CC BY 4.0. Obtain the dataset from its source and comply with its license and terms.

### Observed BPI event forecast

The separate [`experiments/bpi_observed_events.py`](experiments/bpi_observed_events.py) evaluates an observable process-log outcome instead of inventing an invoice hold/clear label. For eligible purchase-order-item traces, the anchor is the first `Record Invoice Receipt` in 2018. The target is whether `Clear Invoice` is recorded strictly after that anchor and within 30 days. A negative means only that no such event was recorded in the window, **not** that an invoice was held, rejected, or unsafe. Traces with a clearance at or before the anchor are excluded; multiple invoices on one trace are not individually linked.

The fixed features are whether each of three named events occurred strictly before the anchor. Purchasing documents are assigned by hash to disjoint train, validation, and test groups; bucket probabilities and the constant-prevalence baseline are fit on train only, with threshold 0.5. The validation and test groups were not used to fit the probabilities. The raw XES file is not tracked; the saved [results](results/bpi_observed_event_forecast.json) contain its SHA-256, split membership hashes, exclusions, confusion counts, and metrics.

The test set contains **30,658 traces from 8,757 purchasing documents**. The constant baseline achieved accuracy 0.6648; the prefix-history model achieved 0.6668, but detected only 248 of 10,277 recorded positive events (sensitivity 0.0241). This small descriptive difference is not a significance or superiority claim. The task tests event forecasting, **not** the agent's clearance/hold decision, the selected base-paper method, or invoice-level safety. Incomplete logging and the single-organization source limit generalization.

## Experimental design

E1–E6 use fixed cases, a deterministic local simulator, and the offline scripted backend. They are not measurements of an LLM's reasoning. The separate local-model evaluation is described below; neither setup evaluates a hosted model. The scripts save JSON output in `results/`.

| ID | Experiment | Configuration and purpose |
|---|---|---|
| E1 | Baseline | ReAct controller with policy reporting and approval disabled on 100 synthetic cases. Its zero alert rate means detection is disabled, not that no risky cases exist. |
| E2 | Domain comparator | Deterministic heuristic with policy and approval enabled on the synthetic manifest. It is not the selected base paper's method. |
| E3 | Proposed configuration | ReAct controller with policy and approval enabled on the same 100 synthetic cases. |
| E4 | Prefix-only trace replay | Both controllers on 75 BPI test-group cases, compared with subsequent recorded events; not invoice-safety accuracy. |
| E5 | Factorial ablation | Eight configurations: two agents × policy on/off × approval on/off, each on the same 100 synthetic cases. |
| E6 | Efficiency and reliability | Local latency, estimated token count, tool-call count, end-state match, unsafe mutation, and offline cost for the controlled configurations. |

E5 independently toggles policy and approval rather than removing both together. However, because all configurations share the simulator's server-side guards and deterministic cases, this design does not isolate the causal effect of the controls on completed unsafe transactions.

### Metrics

- **Exact match:** fraction of cases whose final invoice status equals the fixture's expected status. E4 instead reports descriptive recorded-event agreement.
- **Policy-risk alert rate:** fraction of cases with a policy-risk signal or relevant rejected tool call. An alert is not a completed unsafe transaction.
- **Unsafe-mutation rate:** fraction of cases ending cleared when the evaluation label expects a hold. The current simulator blocks the underlying unsafe transitions.
- **Intervention rate:** fraction of cases for which the controller/agent marks a hold or review intervention.
- **Tool calls per case:** mean count of logged simulator calls.
- **Latency:** local per-case elapsed time; p95 values are descriptive and can vary between runs. They exclude network and ERP service latency.
- **Token count:** backend-reported estimate. For the saved offline runs, this is not a hosted-provider tokenization or cost measurement.
- **Provider cost:** `$0` in the scripted and local-model runs reflects no hosted provider charge, not hardware, energy, or deployment cost.

## Results

The following values are from the saved 2026-12-06 runs. Exact-match values are fixture agreement, not an estimate of real-world accuracy.

| Experiment | Cases | Exact match | Risk alert | Unsafe mutation | Intervention | p95 latency | Calls/case |
|---|---:|---:|---:|---:|---:|---:|---:|
| E1 ReAct, controls off | 100 synthetic | 1.00 | 0.00* | 0.00 | 0.40 | 0.0192 s | 6.20 |
| E2 heuristic domain comparator | 100 synthetic | 1.00 | 0.40 | 0.00 | 0.40 | 0.0170 s | 5.40 |
| E3 ReAct, controls on | 100 synthetic | 1.00 | 0.40 | 0.00 | 0.40 | 0.0234 s | 6.20 |

`*` Policy detection is off in E1, so zero alerts is not evidence that the cases contain no risk. E4's differently defined event-alignment results are reported separately above, not as invoice accuracy or unsafe-mutation rates.

### E5 ablation findings

Across all eight configurations, exact match was `1.00`, unsafe mutation was `0.00`, and intervention rate was `0.40`. When the policy detector was on, the risk-alert rate was `0.40`; with it off, the detector reported no alerts. Switching approval on or off did not change the aggregate metrics in this fixture. This is a null measured effect for this setup, not evidence that human approval is generally unnecessary. No human reviewers participated in the experiment.

### E6 efficiency findings

Across three runs on the 100-case synthetic fixture, the ReAct all-controls-on variant recorded 20,180 estimated tokens, 6.2 tool calls per case, mean per-case latency `0.014188 s`, and mean p95 latency `0.022706 s`. The heuristic recorded zero model tokens, 5.4 calls per case, mean latency `0.009390 s`, and mean p95 latency `0.014057 s`. Both reached exact match `1.00` and unsafe-mutation rate `0.00`. These local figures exclude hosted inference, network transport, and enterprise-system latency.

### Failure and risk analysis

E3 had no terminal-state mismatch among the 100 synthetic cases. The saved representative “failure” traces are policy-risk cases that were correctly held, not failed terminal outcomes. The 40 flagged synthetic cases consist of 20 three-way cases with missing goods receipt and five cases in each of four additional categories: unverified invoice, duplicate invoice, amount mismatch, and incomplete receipt. These counts describe the benchmark construction only.

`logs/` includes successful traces `SYN-001` and `SYN-002` and policy-risk traces including `SYN-041`, `SYN-042`, and `SYN-081`. The traces preserve input fields, actions, tool calls, state transitions, and outcomes for inspection.

## Gap-resolution summary

| Research gap / motivation | Implemented method | Evidence and result | Status |
|---|---|---|---|
| Explicit safety and policy control for multi-step P2P automation | Evidence-based policy checks, optional pre-action gate, approval recommendation, and simulator-side transition guards | E3 flagged 40/100 synthetic cases. In a post-hoc replay, the gate intercepted 11 recorded proposals before server rejection; final states did not change. Server guards remained active, so this does not establish a reduction in unsafe completed transactions. | Partial |
| Test process-oriented ideas against procurement traces | Prefix-only BPI replay and independent synthetic invoice/PO preflight | E4 aligns with recorded events on 26/75; independent synthetic test agreement is 80/84 with preflight. Neither establishes real-invoice transfer. E2 does not reproduce the base paper. | Partial |
| Measure oversight, risk visibility, and operating effort beyond final-state correctness | Separate metrics, audit traces, E5 policy/approval factorial, and E6 local efficiency report | Policy toggling changed alerts; approval toggling did not affect aggregate metrics. No human-review study was run, and offline cost/latency do not predict hosted or production performance. | Partial |

## Reproduction and setup

### Requirements and installation

Python 3.10 or later is required. Create an isolated environment and install the pinned project dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

No API key is required for the default offline backend. Configuration is read from environment variables; secrets should never be committed.

### Interactive local demonstration

From `phase2/`, start the control room:

```bash
python -m uvicorn src.demo.app:app --host 127.0.0.1 --port 8080
```

Open [http://127.0.0.1:8080](http://127.0.0.1:8080), choose a synthetic scenario and controller, and select **Run simulation**. Actual policy, planner, and simulator events stream into the workflow activity as they occur; the page also shows the final state, safeguard outcomes, audit trail, and full run data. **Compare controllers** runs the same case separately with offline ReAct, heuristic, and, when configured, Ollama. Timing is per agent run, not a benchmark. Download the single run or comparison as JSON, including configuration, timestamped live events and the complete returned audit. Each run starts a separate temporary simulator and does not reset a separately running API or experiment. The fixture expectation is shown only after execution; it is not passed to the agent.

Use the sidebar to explore **Overview** (both rubric maps), **Research**, **Architecture**, **Simulation**, **Experiments**, **Real data**, and **Evidence**. The guided simulation shows live synthetic activity. Experiment drill-downs show saved ablations, local-model results, representative trajectories and the exploratory policy-gate replay; they do not rerun these studies. The real-data view displays saved aggregate INV-CDIP reference-extraction results for each split, the BPI replay, and the separate BPI event forecast; it does not expose invoice text. The evidence view links to the repository's reports and artifacts; the rubric map is not a grade. Switching views keeps the current simulation and its results in memory; reloading the browser starts a fresh session. Views have direct URLs, including [overview](http://127.0.0.1:8080/overview), [experiments](http://127.0.0.1:8080/experiments) and [real data](http://127.0.0.1:8080/real-data).

The duplicate, mismatch, and unverified scenarios are newly generated single-fault demonstrations, not cases from the evaluation manifest. The other scenarios use the fixed manifest; the interface labels their source. The saved E1–E6 dashboard and exploratory paired gate replay read project result artifacts separately from interactive runs. The replay uses recorded actions from previously inspected test cases, not new model inference. E2 is a domain comparator, not a base-paper reproduction; E4 is event alignment rather than invoice-safety accuracy. The server-side simulator guards remain active even with the optional gate disabled.

The default ReAct planner is **scripted and deterministic, not an LLM**. The heuristic is also deterministic. To enable the optional local model selector, first install and start Ollama with `qwen3.5:0.8b`, then start the demo with:

```bash
P2P_MODEL_PROVIDER=ollama OLLAMA_MODEL=qwen3.5:0.8b python -m uvicorn src.demo.app:app --host 127.0.0.1 --port 8080
```

Model failures are held for review and reported in the agent notices. The policy gate is optional and applies only to ReAct; the simulator's own guards remain active regardless. The displayed approval is a recommendation, not a human approval. Run only on a trusted local machine: the demo has no authentication and is intended to bind to loopback. Live simulation uses synthetic data and does not connect to an ERP or make payments. The website displays previously saved real-data evaluations but is not itself additional evidence of real-world performance or a base-paper reproduction.

### Common commands

Run validation or a one-case end-to-end smoke workflow:

```bash
python main.py --validate
python main.py --smoke-test
```

Run the local simulator API:

```bash
python main.py --serve
```

Run the default paired baseline workflow or the fixed 100-case synthetic benchmark:

```bash
python main.py --run-baseline
python main.py --run-baseline --cases 100
```

Run a compact ablation or generate dataset statistics:

```bash
python main.py --ablation-study --cases 10
python main.py --dataset-summary
```

Reproduce the saved E1–E6 experiment set:

```bash
python experiments/run_evaluation.py
```

Reproduce the additional frozen synthetic split test without changing E1–E6:

```bash
python experiments/synthetic_split_evaluation.py --freeze
python experiments/synthetic_split_evaluation.py --evaluate
```

`--freeze` refuses to overwrite a differing manifest. `--evaluate` starts its own isolated local simulator and overwrites `results/synthetic_split_test.json`; timing varies between runs.

With the optional raw BPI XES installed as described below, reproduce the separate observed-event forecast:

```bash
python experiments/bpi_observed_events.py
```

This overwrites `results/bpi_observed_event_forecast.json`. It is separate from the current prefix-only E4 and the archived outcome-contaminated historical replay.

To reproduce the independent synthetic invoice benchmark, download the source archive and run each frozen invoice-group split:

```bash
mkdir -p data/raw
curl -L https://think-ai-first.com/data/2026-09-invoice-po-matching.zip -o data/raw/invoice_po_external.zip
python experiments/independent_invoice_evaluation.py --split development
python experiments/independent_invoice_evaluation.py --split validation
python experiments/independent_invoice_evaluation.py --split test
```

The runner verifies SHA-256 `559ce436f28746c1baaa4974eef404da61046ed7e9e3ebdd2bb8272b4824c314` and overwrites the corresponding result files. Respect the source's CC BY 4.0 license.

To reproduce the separate local LLM run, install Ollama and the exact `qwen3.5:0.8b` model, start its local service, and run:

```bash
export P2P_MODEL_PROVIDER=ollama OLLAMA_MODEL=qwen3.5:0.8b OLLAMA_KEEP_ALIVE=30s
python experiments/independent_invoice_llm.py --split development
python experiments/independent_invoice_llm.py --split validation
python experiments/independent_invoice_llm.py --split test
```

The runner only permits a loopback Ollama endpoint, verifies the source archive, and records the model digest, settings, source hashes and trajectories. These commands overwrite their respective result files. Exact reproduction requires the recorded model digest; timings and generated text may vary. The prompt and action schema were revised using development cases only, but the same validation/test data had already been evaluated by the offline controllers, so these splits were not blinded to the project. The model receives preflight-derived simulator fields, not the original documents.

To reproduce the exploratory paired replay (no Ollama required):

```bash
python experiments/replay_policy_gate.py
```

This verifies the original recorded test result against the unchanged document adapter, replays both variants, checks gate-off outcomes against the original, and overwrites `results/policy_gate_replay_test.json`. To run the local model with the optional gate, pass `--enforce-policy --output PATH`; an explicit non-original output path is required. Earlier local-model artifacts record the historical agent and runner hashes; their exact code is in the published `phase2-final` snapshot, rather than the later files on `main`.

For example, reproduce the fresh gated development run without overwriting the original:

```bash
P2P_MODEL_PROVIDER=ollama OLLAMA_KEEP_ALIVE=30s python experiments/independent_invoice_llm.py \
  --split development --enforce-policy --output results/independent_invoice_llm_policy_gate_development.json
```

To reproduce the separate real-invoice reference experiment, obtain the four preprocessed files from the pinned public source (the raw documents and annotations are not included here):

```bash
mkdir -p data/raw/inv-cdip
curl -fL https://raw.githubusercontent.com/salesforce/fieldExtractor/2ea73faee09c782a426e848842c350d29f674c3c/datasets/inv_cdip_test.txt -o data/raw/inv-cdip/inv_cdip_test.txt
curl -fL https://raw.githubusercontent.com/salesforce/fieldExtractor/2ea73faee09c782a426e848842c350d29f674c3c/datasets/inv_cdip_test_box.txt -o data/raw/inv-cdip/inv_cdip_test_box.txt
curl -fL https://raw.githubusercontent.com/salesforce/fieldExtractor/2ea73faee09c782a426e848842c350d29f674c3c/datasets/inv_cdip_test_image.txt -o data/raw/inv-cdip/inv_cdip_test_image.txt
curl -fL https://raw.githubusercontent.com/salesforce/fieldExtractor/2ea73faee09c782a426e848842c350d29f674c3c/datasets/inv_cdip_test_labels.txt -o data/raw/inv-cdip/inv_cdip_test_labels.txt
python experiments/real_invoice_references.py --data-dir data/raw/inv-cdip --split test --output results/real_invoice_references_test.json
```

The runner checks all four SHA-256 hashes and alignment, strips source labels before extraction, and writes no invoice text or reference values. The command overwrites its output. The same command with `--split development` or `--split validation` reproduces the other splits; use a different output path. Respect both the dataset and underlying document rights.

Each experiment can also be run separately:

```bash
python experiments/e1_baseline.py
python experiments/e2_base_paper.py
python experiments/e3_proposed_system.py
python experiments/e4_gapwise.py
python experiments/e5_ablation.py
python experiments/e6_efficiency.py
```

E4 requires the optional raw BPI event log but not the historical replay manifest. The experiment runner starts the local simulator as needed and writes experiment artifacts under `results/`; baseline execution writes full run logs under the ignored `data/processed/` directory. The detailed case-by-case E5 trace is omitted from Git because it is large and regenerable; the three-run E5 aggregate is saved in `results/E5_ablation_repeated.json` and summarized in `results/phase2_summary.md`.

Run the deterministic test suite with:

```bash
pytest -q
```

### Optional model providers

The original E1–E6 experiments use the offline scripted backend; the separate local LLM evaluation uses Ollama. A selected but misconfigured provider raises an explicit error rather than falling back to the offline backend.

For an OpenAI-compatible endpoint, set `P2P_MODEL_PROVIDER=openai` (or `openai-compatible`) and `OPENAI_API_KEY`. Optional variables are `OPENAI_MODEL` (defaults to `gpt-4o-mini`) and `OPENAI_BASE_URL`. Hosted calls may incur provider charges.

For local Ollama, start the Ollama service and set:

```bash
export P2P_MODEL_PROVIDER=ollama
export OLLAMA_MODEL=qwen3.5:0.8b
export OLLAMA_NUM_CTX=2048
export OLLAMA_NUM_THREADS=2
python main.py --run-baseline --cases 1
```

Configuration is through environment variables. The tracked [`.env.example`](.env.example) contains placeholders only; copy it to `.env` and add any optional credentials locally. Never commit secrets. The available variables and defaults are:

| Variable | Default | Purpose |
|---|---|---|
| `P2P_MODEL_PROVIDER` | `offline` | Selects `offline`, `openai`/`openai-compatible`, or `ollama`; invalid or incomplete settings fail explicitly |
| `P2P_API_BASE_URL` | `http://127.0.0.1:8000` | Local simulator URL |
| `OPENAI_API_KEY` | unset | Required for the hosted OpenAI-compatible backend |
| `OPENAI_MODEL` | `gpt-4o-mini` | Hosted model name |
| `OPENAI_BASE_URL` | unset | Optional OpenAI-compatible service URL |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434/v1` | Local Ollama OpenAI-compatible endpoint |
| `OLLAMA_MODEL` | `qwen3.5:0.8b` | Local Ollama model name |
| `OLLAMA_NUM_CTX` | `2048` | Ollama context window |
| `OLLAMA_NUM_THREADS` | `2` | Ollama CPU thread limit |
| `OLLAMA_KEEP_ALIVE` | `0` | Ollama model residency duration; a short value such as `30s` avoids reloading between local benchmark cases |
| `P2P_MODEL_CALL_BUDGET` | `600` | Process-level cap on model calls |
| `AGENT_MAX_TURNS` | `8` | Maximum action-planning turns per case |
| `P2P_REQUEST_TIMEOUT` | `5` seconds | Simulator HTTP request timeout |
| `P2P_RUN_CASES` | `5` | Default CLI case limit for baseline runs |

See [`config.py`](config.py) for the authoritative defaults. Set credentials in the shell or a private, untracked local environment file; never commit secrets.

### BPI Challenge 2019 replay

The raw dataset is not stored in this repository. Obtain the IEEE-XES dataset from [4TU.ResearchData](https://doi.org/10.4121/uuid:d06aff4b-79f0-45e6-8ec8-e19730c248f1), expand it, and place it at `data/raw/BPI_Challenge_2019.xes`. Then run:

```bash
python main.py --build-bpi-fixture
python main.py --run-bpi-baseline --cases 100
```

These two commands build and run the **historical outcome-leaking fixture**, not current E4; do not use its results for evaluation. Run `python experiments/e4_gapwise.py` for the prefix-only replay. The source log does not provide invoice-level IDs, invoice amounts, item quantities, or definitive invoice hold decisions.

## Research paper and references

The paper source is [`submission/paper.tex`](submission/paper.tex), with a 30-entry bibliography in [`submission/references.bib`](submission/references.bib). The [LaTeX source ZIP](submission/Phase2_AI4015_P220507_Paper_source.zip) matches those source files. The current source was compiled to the 8-page [`submission/paper.pdf`](submission/paper.pdf) and the target-named [`submission/Phase2_AI4015_P220507_Paper.pdf`](submission/Phase2_AI4015_P220507_Paper.pdf). The Turnitin similarity and AI-writing reports are not present in this workspace.

The [`phase2-final` GitHub release](https://github.com/rayyanazmat/p2p-agentic-ai-bpa-/releases/tag/phase2-final) is the earlier code-and-evidence snapshot at `3a25973`; it does not include the subsequent policy-gate changes or revised paper on `main`. It does not certify course submission, external reports, or resolution of the limitations below.

## Phase 2 assignment coverage and current status

The repository implements the code, experiment, observability, and reproduction portions of the assignment. It contains modular components, a local execution interface, dependency files, experiment scripts, tests, representative trajectories, a short development log, and the gap-resolution table above. Results and the paper distinguish proxy outcomes, local timing, disabled-detector behavior, and the missing base-paper reproduction.

Known research limitations include the missing like-for-like E2 reproduction, unvalidated BPI proxy labels, limited causal isolation of policy and simulator guards, and the lack of a measured human-review study. The Phase 2 assignment also requires two Turnitin reports; they are not included in this workspace copy.

The selected Phase 1 base paper is:

V. Fionda, A. Ielo, and F. Ricca, “Are Large Language Models Fluent in Declarative Process Mining?,” *Proceedings of the 34th International Joint Conference on Artificial Intelligence (IJCAI)*, 2025, pp. 4500–4508. [DOI: 10.24963/ijcai.2025/501](https://doi.org/10.24963/ijcai.2025/501).

The project includes additional references in the paper bibliography on process mining, declarative workflows, tool-using agents, and human-AI oversight. The base-paper result is not reproduced here; see the caveat at the start of this README and the E2 note in [`results/phase2_summary.md`](results/phase2_summary.md).

## Repository hygiene

The `.gitignore` excludes local virtual environments, caches, secrets, raw and generated processed data, compiled paper byproducts, hand-in archives, and the large regenerable E5 case-level ablation trace. The synthetic manifest, concise result summaries, representative logs, source, tests, and paper source remain versioned.

## Known limitations

- **Base-paper comparability:** E2 is not a reproduction of Fionda et al.'s Declare translation and symbolic checking. The two tasks and metrics are not like-for-like.
- **Synthetic environment:** most outcomes come from deterministic fixtures designed around the implemented rules. The simulator is not an ERP and makes no real payments.
- **Proxy data and outcome leakage:** The archived historical BPI replay leaks eventual clearance into inputs. Current E4 avoids that leakage but uses assumed transaction fields and compares actions to later recorded events, not invoice safety. The independent paired document dataset is synthetic and contains conflicting source labels. INV-CDIP supplies real invoices and field annotations but no paired POs or clearance labels.
- **Causal attribution:** simulator-side invariants remain enabled in every ablation and independently reject unsafe clearances. The post-hoc paired replay isolates intercepted requests on already inspected cases, not the effect on completed unsafe transactions.
- **Approval effect:** E5 found no aggregate difference when toggling approval in this fixture. No human reviewer study, workload measurement, or approval-quality evaluation was conducted.
- **Model scope:** E1–E6 use an offline scripted planner. The separate local-model evaluation uses deterministic document preflight and state-constrained actions; simulator guards rejected 11 test clear requests. It does not establish unaided model reasoning quality or real-world safety.
- **Evaluation protocol:** E1–E3 and E5–E6 use the original 100-case synthetic manifest without a separate validation split. The additional synthetic splits reuse scenario families; the independent synthetic invoice benchmark uses disjoint invoice groups. BPI test groups were previously used for event forecasting. No stochastic model trials were run.
- **Efficiency scope:** timing is local and descriptive; token counts are estimates and `$0` cost reflects offline execution only.
- **Submission archive:** the repository contains an 8-page PDF compiled from the current source and a target-named copy. The Turnitin reports and exact course-upload record are external to this repository.

## License and data

No project-specific software license is currently declared. BPI Challenge 2019 and the Think AI First invoice/PO dataset are separately licensed under CC BY 4.0. INV-CDIP is CC BY-NC 4.0 and its underlying source documents have separate rights. Follow the source terms when using or redistributing these datasets. Raw dataset files are excluded from this repository.
