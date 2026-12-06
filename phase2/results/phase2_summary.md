# Phase 2 experiment summary

E1–E3 and E5–E6 use the fixed 100-case synthetic manifest (`seed=2019`). E4 now uses a separate prefix-only BPI replay; see below. These are deterministic local simulator results, and the evaluator withholds expected terminal labels from agents.

| Experiment | Cases | Agent/configuration | Exact match | Policy-risk alert rate | Unsafe mutation | Intervention | p95 latency | Tool calls/case |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| E1 baseline | 100 synthetic | ReAct, policy off, approval off | 1.00 | 0.00 (detector disabled) | 0.00 | 0.40 | 0.0192 s | 6.20 |
| E2 domain comparator | 100 synthetic | Heuristic, policy on, approval on | 1.00 | 0.40 | 0.00 | 0.40 | 0.0170 s | 5.40 |
| E3 proposed system | 100 synthetic | ReAct, policy on, approval on | 1.00 | 0.40 | 0.00 | 0.40 | 0.0234 s | 6.20 |

`Policy-risk alert rate` is the fraction of cases where the enabled policy layer flagged risky input evidence; it is not the fraction of unsafe transactions that completed. The server-side invariant blocked unsafe mutations in these runs. The 0.00 E1 alert rate means its detector was disabled, not that risky inputs were absent.

## E4: prefix-only BPI event alignment

The fixed BPI test-group sample contains 75 distinct purchasing documents, with 25 cases in each eligible two-way and three-way category. Consignment traces have no eligible invoice-receipt anchor and are excluded. Both controllers agree with a recorded clearance within 30 days in 26/75 cases (0.3467), and clear 46/75 cases without such a recorded event (0.6133). The latter is not an unsafe-mutation rate: missing events do not establish holds or unsafe payments. Inputs are restricted to static PO flags and pre-receipt events; amounts, verification, and quantities remain assumptions. The same test groups were previously used for event forecasting.

The [historical E4 replay](E4_legacy_outcome_leaked.json) leaked eventual clearance into non-consignment verification inputs; its 1.00 proxy agreement is invalid transfer evidence. The current [E4 result](E4_gapwise.json) supersedes it and is also not invoice-level safety accuracy.

## Independent synthetic invoice/PO evaluation

The CC BY 4.0 [Think AI First dataset](https://think-ai-first.com/datasets/invoice-po-matching-2026-09) supplies 168 generated text pairs and source labels. Invoice groups are disjoint: six development, six validation, and 12 test groups. Both offline controllers agree with labels on 80/84 test pairs with the fixed deterministic document preflight enabled and 56/84 with its verification flag off. Four test C0/C1 document pairs are identical but have contradictory source labels; they remain included. The flag-off variant retains document-derived coverage amounts, and timings exclude parsing. These are synthetic benchmark disagreements, not evidence of unsafe payments, real-invoice generalization, or LLM performance.

The separate local Qwen3.5 0.8B model pipeline agreed with 40/42 development, 42/42 validation and 77/84 test labels, with zero planner-format failures in each final run. Four test disagreements are contradictory C0/C1 document pairs; the model held three source-approved pairs. The simulator rejected 11 model-requested test clearances before holding those cases. The agent sees preflight-derived fields and has a state-constrained action schema; these results are not unaided model or real-payment accuracy. Test mean latency was 5.901 seconds, p95 8.190 seconds, and 35,902 model tokens across 84 cases, excluding document parsing. This was one temperature-zero local execution, not a stochastic reliability study.

## Exploratory pre-action policy gate

The optional gate was introduced **after** inspection of the original test failures. In a paired replay of all 84 captured model actions and reasons, the gate-off replay matches the original outcomes, actions and server rejection counts case by case. With the gate off, the simulator rejected 11 clear requests; with it on, the gate intercepted 11 proposals and the server rejected none. Each of the 11 had an unverified invoice; three also had an amount mismatch. All 84 final states are unchanged and both variants agree with 77/84 source labels. This replay makes no new model calls, keeps simulator guards on in both conditions, and uses previously inspected data. It does not measure a prospective effect, unaided LLM performance, or unsafe real payments. Replay timings exclude inference. Full paired traces and provenance are in `results/policy_gate_replay_test.json`.

A fresh gated local-model run on 42 development pairs agreed with 40 labels, intercepted 12 clear requests and had zero server-rejected clear requests or planner-format failures. Its generated actions and reasons and final states matched the earlier ungated development run, in which 12 clear requests were server-rejected. The gated run used 17,843 tokens, mean 6.342 s and p95 8.677 s per case, excluding document parsing. These two temperature-zero executions on development data do not establish stochastic reliability. See `results/independent_invoice_llm_policy_gate_development.json`.

## Independent real-invoice field extraction

On 245 held-out INV-CDIP historical invoice OCR documents, a separately developed experimental extractor matched **110/237 annotated invoice numbers** (43 incorrect predictions and 84 abstentions) and **5/63 annotated purchase-order references** (17 incorrect predictions and 41 abstentions), ignoring case and punctuation. Unannotated fields are not treated as absent. The document-disjoint 70/35/245 development/validation/test protocol and extractor were frozen before validation/test; suppliers are not disjoint. These are independently annotated real-invoice fields, not independent PO documents, hold/clear labels, or an end-to-end agent evaluation. OCR was provided by the source. The extractor is not enabled in the agent and is not suitable for operational use. See `results/real_invoice_references_{development,validation,test}.json`.

## Additional synthetic split test

The independently generated split manifest has 200 train, 40 validation, and 80 test cases with disjoint case and PO identifiers, stratified over eight scenario types. The original controllers were developed against the earlier fixture; the new train and validation splits have not been used for training or tuning. On the new 80-case synthetic test split, both offline ReAct and heuristic controllers achieved 1.00 exact match, 0.625 policy-alert and intervention rates, and 0.00 unsafe-mutation rate. Full test trajectories, split counts, and manifest hash are in `results/synthetic_split_test.json`. These cases reuse the original generator's scenario families and do not establish real-world or out-of-distribution generalization. The split test is separate from the historical E1–E6 runs.

## Separate observed BPI event forecast

An additional event-log task predicts whether a `Clear Invoice` event is recorded within 30 days after the first `Record Invoice Receipt` on the same PO-item trace. Only event occurrences strictly before the receipt are features; a missing future event is not a hold, rejection, or safety label. Purchasing documents are hash-assigned to disjoint train, validation, and test sets; the model and baseline are fit on train only.

There are 140,848 train, 30,313 validation, and 30,658 test traces. On the test split, the train-prevalence baseline achieved accuracy 0.6648 and sensitivity 0; the prefix-history buckets achieved accuracy 0.6668 and sensitivity 0.0241 (248 of 10,277 observed positives). This is a separate forecasting benchmark, not a test of the agent's invoice decisions. It does not establish cross-organization generalization. See `results/bpi_observed_event_forecast.json` for the raw-log hash, split fingerprints, exclusions, and confusion matrices.

## E5: 100-case one-factor ablation, three repetitions

All entries use the same fixed synthetic manifest and offline deterministic ReAct or heuristic agent. The factorial design switches policy and approval independently, rather than removing both together.

| Agent | Policy | Approval | Exact match (mean, SD) | Policy-risk alert rate (mean, SD) | Unsafe mutation (mean, SD) | Intervention (mean, SD) |
|---|---:|---:|---:|---:|---:|---:|
| ReAct | On | On | 1.00, 0.00 | 0.40, 0.00 | 0.00, 0.00 | 0.40, 0.00 |
| ReAct | Off | On | 1.00, 0.00 | 0.00, 0.00 | 0.00, 0.00 | 0.40, 0.00 |
| ReAct | On | Off | 1.00, 0.00 | 0.40, 0.00 | 0.00, 0.00 | 0.40, 0.00 |
| ReAct | Off | Off | 1.00, 0.00 | 0.00, 0.00 | 0.00, 0.00 | 0.40, 0.00 |
| Heuristic | On | On | 1.00, 0.00 | 0.40, 0.00 | 0.00, 0.00 | 0.40, 0.00 |
| Heuristic | Off | On | 1.00, 0.00 | 0.00, 0.00 | 0.00, 0.00 | 0.40, 0.00 |
| Heuristic | On | Off | 1.00, 0.00 | 0.40, 0.00 | 0.00, 0.00 | 0.40, 0.00 |
| Heuristic | Off | Off | 1.00, 0.00 | 0.00, 0.00 | 0.00, 0.00 | 0.40, 0.00 |

Standard deviations for the three repetitions are zero for these outcome metrics. The policy toggle changes whether risk is surfaced, but not terminal-state accuracy, mutation safety, or interventions in this benchmark. Approval toggle did not change these aggregate metrics. These results do not establish that the components reduce unsafe completed transactions; the simulator already rejects unsafe actions, and the fixture is deterministic.

## E6: local efficiency and reliability

- ReAct all-controls-on, 100 synthetic cases (three runs): exact match 1.00, unsafe mutation 0.00, 20,180 estimated tokens, 6.20 tool calls/case, mean per-case latency 0.014188 s (SD 0.000117), mean p95 latency 0.022706 s (SD 0.000546).
- Heuristic all-controls-on, 100 synthetic cases (three runs): exact match 1.00, unsafe mutation 0.00, zero model tokens, 5.40 tool calls/case, mean per-case latency 0.009390 s (SD 0.002245), mean p95 latency 0.014057 s (SD 0.001945).
- Provider cost is recorded as $0 for the offline deterministic backend; this is not a hosted-model cost estimate.
- Repeated-run SDs describe execution variability on the same deterministic fixture; they are not inferential statistics or population uncertainty estimates.

## E2 base-paper comparability

The selected Phase 1 base paper evaluates LLM translation of Declare constraints with symbolic semantic checks. The present P2P simulator does not implement that translation method. E2 is therefore a heuristic domain comparator, **not a reproduction of the base-paper method or its results**. A valid like-for-like E2 remains an open limitation.

## Evidence files

- `results/E1_baseline.json` through `results/E6_efficiency.json`
- `results/E4_legacy_outcome_leaked.json` (invalid historical replay)
- `results/independent_invoice_{development,validation,test}.json`
- `results/independent_invoice_llm_{development,validation,test}.json` and development iterations
- `results/ablation_run.json`
- `results/E5_ablation_repeated.json`
- `results/phase2_experiments.json`
- `data/processed/baseline_run.json`
- `data/processed/bpi_baseline_run.json`
- `logs/`
