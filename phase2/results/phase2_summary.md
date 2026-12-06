# Phase 2 experiment summary

Regenerated on 2026-12-06 from the fixed 100-case synthetic manifest (`seed=2019`) and the 100-case BPI-derived replay manifest. These are deterministic local simulator results. The evaluator withholds the explicit expected terminal label from agents. However, the BPI replay builder derives invoice verification from the eventual clearance outcome for non-consignment cases, leaking the proxy target into inputs; the BPI result is not a valid transfer test.

| Experiment | Cases | Agent/configuration | Exact match | Policy-risk alert rate | Unsafe mutation | Intervention | p95 latency | Tool calls/case |
|---|---:|---|---:|---:|---:|---:|---:|---:|
| E1 baseline | 100 synthetic | ReAct, policy off, approval off | 1.00 | 0.00 (detector disabled) | 0.00 | 0.40 | 0.0192 s | 6.20 |
| E2 domain comparator | 100 synthetic | Heuristic, policy on, approval on | 1.00 | 0.40 | 0.00 | 0.40 | 0.0170 s | 5.40 |
| E3 proposed system | 100 synthetic | ReAct, policy on, approval on | 1.00 | 0.40 | 0.00 | 0.40 | 0.0234 s | 6.20 |
| E4 transfer | 100 BPI-derived proxy | ReAct, policy on, approval on | 1.00* | 0.55 | 0.00* | 0.55 | 0.0214 s | 6.17 |
| E4 transfer | 100 BPI-derived proxy | Heuristic, policy on, approval on | 1.00* | 0.55 | 0.00* | 0.55 | 0.0131 s | 5.39 |

`Policy-risk alert rate` is the fraction of cases where the enabled policy layer flagged risky input evidence; it is not the fraction of unsafe transactions that completed. The server-side invariant blocked unsafe mutations in these runs. The 0.00 E1 alert rate means its detector was disabled, not that risky inputs were absent.

`*` BPI-derived outcomes are reconstructed proxy labels, and inputs leak the outcome. Do not interpret these as invoice accuracy, prediction, or evidence of transfer.

## Additional synthetic split test

The independently generated split manifest has 200 train, 40 validation, and 80 test cases with disjoint case and PO identifiers, stratified over eight scenario types. The original controllers were developed against the earlier fixture; the new train and validation splits have not been used for training or tuning. On the new 80-case synthetic test split, both offline ReAct and heuristic controllers achieved 1.00 exact match, 0.625 policy-alert and intervention rates, and 0.00 unsafe-mutation rate. Full test trajectories, split counts, and manifest hash are in `results/synthetic_split_test.json`. These cases reuse the original generator's scenario families and do not establish real-world or out-of-distribution generalization. The split test is separate from the historical E1–E6 runs.

## Separate observed BPI event forecast

An additional event-log task predicts whether a `Clear Invoice` event is recorded within 30 days after the first `Record Invoice Receipt` on the same PO-item trace. Only event occurrences strictly before the receipt are features; a missing future event is not a hold, rejection, or safety label. Purchasing documents are hash-assigned to disjoint train, validation, and test sets; the model and baseline are fit on train only.

There are 140,848 train, 30,313 validation, and 30,658 test traces. On the test split, the train-prevalence baseline achieved accuracy 0.6648 and sensitivity 0; the prefix-history buckets achieved accuracy 0.6668 and sensitivity 0.0241 (248 of 10,277 observed positives). This is a separate forecasting benchmark, not a test of the agent's invoice decisions or a repair of historical E4. It does not establish cross-organization generalization. See `results/bpi_observed_event_forecast.json` for the raw-log hash, split fingerprints, exclusions, and confusion matrices.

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
- `results/ablation_run.json`
- `results/E5_ablation_repeated.json`
- `results/phase2_experiments.json`
- `data/processed/baseline_run.json`
- `data/processed/bpi_baseline_run.json`
- `logs/`
