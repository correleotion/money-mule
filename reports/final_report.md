# AML Investigation Prioritization System — Final Report

Account-level AML risk ranking to prioritize investigations. This is **not** a money-mule
identification system: labels are proxy-positive, derived from simulated laundering patterns.

> Research prototype using synthetic data and proxy labels. A high score indicates similarity to
> simulated suspicious intermediary behavior; it does not establish that an account or person is a
> money mule or has committed wrongdoing. Human review is required.

## 1. Summary
- Data: IBM AMLworld HI-Small (synthetic). Task: rank accounts by proxy-positive risk one day ahead.
- Best model, frozen on validation and scored once on test: **Random Forest on 67 transaction +
  temporal/behavioral inputs (E3) with SMOTE 2,250**. Test (82,257 accounts, 41 proxy positives):
  AP 0.052 [0.014, 0.156], 8 of 41 positives in the top 100 (recall 19.5%, lift 161). The transparent
  rule baseline gets AP 0.0013 and no positives in the top 100; random gets AP 0.0006.
- Account-graph features add AP on validation; Entity/Bank Knowledge Graph features add about nothing
  on top of them. Validation performance exceeds test performance, as expected after selecting on validation.
- Evidence is limited by very few positives (45 train, 52 validation, 41 test). Most between-model
  differences are not established.

## 2. Dataset & Validation Gate
HI-Small passes the 10-item gate (`reports/dataset_gate.md`): schema, graph, time, pattern, role, negative
semantics, scale, leakage feasibility, access, and a 40-attempt human audit (40 agree, 0 disagree).
Only 2022-09-01 to 2022-09-10 is used, because background activity collapses afterwards (EDA).
LI-Small passed the automated gate but is not used for modeling. Source: Altman et al., NeurIPS 2023.

## 3. Proxy Label Methodology
Option B (typology-differentiated intermediary roles; `docs/labeling_protocol.md`). Snapshot rules:
label 1 = qualified on the label day with inbound and outbound transfers to other accounts in the
4-day observation window; label 0 = never in any laundering attempt with the same activity check;
others unlabeled. Self-transfers do not count (a self-transfer does not forward money). Temporal split:
4 observation days, 1 embargo day, 1 label day; train/validation/test label days Sep 6/8/10.
Rows/positives: train 141,366/45, validation 82,412/52, test 82,257/41.
Pre-registered E6 (Option A) gives almost identical positives (49/52/39), so it is a weak stress test.

## 4. Feature Engineering (`docs/feature_dictionary.md`)
All features use only the observation window; no labels, Patterns, typology or later transactions.
E2: 33 transaction features. E3: +34 temporal/behavioral (67). E4a: +6 Account graph (73).
E4b: +8 Entity/Bank KG features (81). E5 variants (48/54/62) drop behavioral columns that overlap the
label rules. No branch, device or address data exists in the dataset.

## 5. Modeling & Ablation Results (validation, 52 positives, 3 seeds averaged)
| Model | AP | Hits@100 |
|---|---:|---:|
| E0 random | 0.0007 | 0.05 |
| E1 rule B (`unique_all_counterparties`) | 0.002 | 0 |
| E2 RF / LightGBM (SMOTE) | 0.121 / 0.135 | 8 / 10 |
| E3 RF (SMOTE) / LightGBM (weight 50) | 0.097 / 0.099 | 12 / 10 |
| E4a RF (SMOTE) | 0.121 | 12 |
| E4b RF (SMOTE) | 0.123 | 12 |
| E4b_E5 RF (SMOTE) | 0.187 | 13 |
- Models beat rule B (paired intervals exclude zero). Account graph features raise AP over E3; the
  Entity/Bank KG features raise it by about 0.001 [-0.012, +0.016] over E4a (not shown to help).
- E5 variants score at least as well as full sets, so label-adjacent behavioral columns are not driving
  validation performance. Hyperparameters: RF default is best on the grid; tuned LightGBM is not
  distinguishable from default. Imbalance: SMOTE 2,250 or low class weight; more oversampling hurts and
  distorts scores (`reports/balance_comparison.md`). Details: `tree_baselines.md`, `tree_ablation.md`.

## 6. Evaluation
Primary metrics are PR-AUC (AP) and Precision/Recall/Lift@K with tie-safe Top-K counting; accuracy is
not reported. One-shot test (frozen arms, `reports/tree_baselines.md`):
| Model | AP | Hits@100 | Recall@100 |
|---|---:|---:|---:|
| E1 rule B | 0.0013 | 0 | 0% |
| E2 RF / LightGBM | 0.011 / 0.034 | 2 / 3 | 4.9% / 7.3% |
| **E3 RF** / LightGBM | **0.052** / 0.047 | **8** / 6 | **19.5%** / 14.6% |
E3 beats E2 on test (RF AP +0.041 [+0.002, +0.132]). Capacity view on validation: reviewing the top 25 / 100 /
1,000 accounts finds 8 / 12 / 14 of 52 proxy positives (precision 32% / 12% / 1.4%).
Intervals are paired bootstrap, conditional on frozen models, and exclude training uncertainty.

## 7. Explainability (`reports/explain_and_robustness.md`)
SHAP shows the model relies mostly on `recent_vs_earlier_window_change` (about 6 times the next
feature), then inbound recency, weekend share, ACH payment share and new-counterparty rate. The top-ranked
accounts share a high ACH share and a recent activity jump, including false positives. SHAP describes the
model, not causes; the top feature is label-adjacent in the dictionary (see E5).

## 8. Robustness
- Label shuffle: models trained on permuted labels fall to the random floor (AP 0.0006-0.0018).
- E5: removing label-adjacent columns does not lower validation AP. E6: Option A labels give the same AP
  within noise (-0.001 [-0.015, +0.013]) but the labels are nearly identical.
- Learning curve over real train positives (`reports/learning_curve.md`; Logistic Regression, E5 48 inputs,
  SMOTE 2,250, validation): mean AP 0.039 / 0.056 / 0.068 / 0.089 and hits@100 5.9 / 8.5 / 9.8 / 11.0 with
  15 / 25 / 35 / 45 positives. The pre-registered reading was "flat" (rise from 25 to 45 not above the subset
  SD), but that rule was badly designed and the curve still rises at 45. Treat it as suggestive, not proof,
  that more real positives would help; all subsets come from the same 45 positives and the curve cannot size
  the gain at about 85.
- Missed positives: 40 of 52 validation positives fall outside the top 100, mainly STACK (22 of 25) and
  CYCLE (13 of 15). Gather-scatter, fan-in and fan-out positives are all captured (small counts).

## 9. Dashboard
`streamlit run app/streamlit_app.py` shows the validation snapshot only: alert queue with a review-capacity
slider, account profile with on-demand SHAP, one-hop network explorer, observation-window transactions,
capacity curve and score distribution, and the limitations disclaimer verbatim. It never loads the test split.

## 10. Limitations & Governance
- Synthetic data and simulated laundering; proxy labels, not confirmed mules. Results may not transfer.
- Few positives; wide intervals; one test scoring. Validation numbers are optimistic (selection on validation).
- Test was scored once for the frozen E3/E2 arms; later changes (second train snapshot, new features) would
  make the test set a selection set and require a fresh evaluation plan.
- A model score must not trigger automated action against a person; human review is required. Behavioral
  features overlap the label rules (E5); FIFO provenance, 24-hour forwarding and other thresholds are
  design hypotheses; the 4-day observation window is a design choice without sensitivity testing.
- Advisor sign-off on the Option E label decision is not recorded in the repository.

## 11. Conclusion
With cutoff-safe features, a Random Forest ranks proxy-positive intermediaries far above a transparent rule
and above random (test lift about 160 in the top 100), but still misses most positives (recall about 20%
at 100 reviews), and structured patterns such as STACK and CYCLE remain hard. Account-level transaction
and temporal features carry most of the signal; Account graph features help on validation; typed Entity/Bank
relations did not add value here. Next steps: a second training snapshot with a fresh evaluation plan,
richer graph features for STACK/CYCLE, and labels that differ more from the simulator's patterns.

## 12. Separate HI-Large September follow-up (Plan B, 2026-10-27)

This supplements the original Small results; it does not replace or re-score
Small. Plan B was selected after September validation, before its test scores.
Test observation is Sep 5-8, 2022, with Sep 10 labels. The original Large train,
FX/preprocessing, 67 inputs, RF settings, SMOTE 2,250 and seeds 42/43/44 were
retained. All six reconstructed model/seed validation vectors matched the
frozen September reference before one-shot test evaluation.

On 296,450 eligible accounts / 189 proxy positives, RF+SMOTE has AP 0.113826,
20 hits@100 (precision 20%, recall 10.58%); RF baseline has AP 0.126833 and
28 hits@100 (28%, 14.81%). Rule B AP is 0.002355 with zero hits@100. SMOTE
minus Rule B AP is +0.111470, conditional paired-bootstrap 95% CI
[0.070919, 0.161853], meeting the frozen primary rule. SMOTE minus RF is
-0.013007 [-0.035370, 0.004635], so no SMOTE gain over RF is established.
Both learned arms miss all 10 sparse test positives (<=3 external observation
transactions). The original six sparse validation misses are now fully reviewed.

Ambiguity exclusion removes 849/395/424 otherwise eligible negative/unknown
train/validation/test rows and zero eligible positives in each split. High-flow
flags remain (5/2/3); these may merge bank identities and are coverage limitations.
Results apply to the retained cohort, with synthetic labels and close,
overlapping observation windows. Conditional account bootstrap omits training,
selection and network/time uncertainty. No Large Dataset Gate 10/10 claim is made.

Details: [Plan B completion](hi_large_september_completion.md) and
[pre-test review](hi_large_september_pretest.md). At B completion, Plan C had not
been run. The subsequent, separate comparison is reported in Section 13 below;
the B test itself does not establish that more snapshots will help.

## 13. HI-Large calendar follow-up (Plan C, 2026-10-28)

The October 20 frozen protocol compares one training snapshot (Sep 5 labels)
with four (Sep 5/12/19/26), using the same Oct 5-8 observations / Oct 10 labels
for validation. Both arms use 67 E3 features, first-train-only FX, preprocessing
fitted within their own train rows, RF 300 trees / leaf 5 / sqrt, SMOTE target
2,250, seeds 42/43/44, and all eligible negatives. Small and B are unchanged.

Single training contains 501,690 rows / 214 positives. Four snapshots contain
1,645,982 account-time rows / 829 positive rows, representing 623,916 unique
accounts / 759 unique positive accounts; 1,022,066 rows repeat an account across
snapshots. Validation has 372,099 accounts / 232 positives, including 13 sparse
positives (C threshold <=4 external observation transactions). Ambiguity
exclusion removes zero otherwise eligible positives in every C snapshot.

| Common October validation | Single snapshot | Four snapshots |
|---|---:|---:|
| AP of seed-averaged scores | 0.106495 | 0.147170 |
| Hits@25 / 50 / 100 | 18 / 23 / 27 | 23 / 33 / 34 |
| Precision@100 | 27% | 34% |
| Recall@100 | 11.64% | 14.66% |
| Sparse TP@100 | 2/13 | 4/13 |
| Sparse FP@100 | 32 | 12 |

The primary AP difference is +0.040674, conditional paired class-stratified
account-bootstrap 95% CI [0.019284, 0.063974] (500 paired draws, seed 42).
Each of seeds 42/43/44 improves, satisfying the frozen criterion. Hits@100 gain
is +7 [1,14]. Rule B has AP 0.002274 and zero hits@100; the 200-draw random
baseline has mean AP 0.000660 and 0.075 hits@100. Five train-label permutation
diagnostics yield AP 0.001102-0.001335, below the actual four-snapshot seed-42
AP 0.145755 in all five cases. Their full metrics are in the linked report/evidence; they are
negative controls, not a formal significance test or proof of no leakage.

This supports adding these training snapshots on this common synthetic proxy
validation. It does not isolate positive count: recency, negatives and repeated
accounts also change. The fixed absolute SMOTE target changes the oversampling
multiplier (10.51 versus 2.71) and resampled positive proportion (0.447% versus
0.137%). Both arms use SMOTE; no comparison with plain RF is established here.
Account bootstrap conditions on fixed models and class counts, excluding training,
selection and graph/time uncertainty. Sparse definitions and validation cohorts
differ from B, so B/C AP values must not be read as a paired gain.

At completion of this validation experiment, the November 4 test (observations
Oct 30-Nov 2) remained reserved. In a separately authorized November 14 preparation,
all six saved models reproduced validation, and test features were prepared.
Scoring initially stopped before prediction because account-number ambiguity
exclusion loses one otherwise eligible proxy positive: 197 are retained from 198
before exclusion. On November 15, Poom explicitly authorized proceeding on this
retained cohort with disclosure; the subsequent test is reported in Section 14.
The no-positive-loss gate remains unmet. See the
[pre-test coverage review](hi_large_calendar_test_pretest.md).
No Large Dataset Gate 10/10 claim is made.

Details: [Plan C report](hi_large_calendar.md),
[evidence manifest](hi_large_calendar_evidence/manifest.json), and
[runbook](../docs/hi_large_calendar_runbook.md).

## 14. HI-Large Calendar November test (2026-11-15)

Observation Oct 30-Nov 2, embargo Nov 3, labels Nov 4, 2022. The six saved
Calendar models (single/four snapshots, seeds 42/43/44) and their original
train-only median/scaling and first-train FX were used without refitting,
test resampling or tuning. Each original validation vector was reproduced
before test extraction, to absolute tolerance 1e-12.

| Common November test | Single snapshot | Four snapshots |
|---|---:|---:|
| AP of seed-averaged account scores | 0.110177 | 0.150122 |
| Hits@25 / 50 / 100 | 17 / 21 / 27 | 22 / 26 / 32 |
| Precision@100 | 27% | 32% |
| Recall@100 | 13.71% | 16.24% |
| Lift@100 | 545.09 | 646.04 |
| Sparse positives retrieved@100 | 2/12 | 3/12 |
| Sparse false positives@100 | 70 | 49 |

The retained test contains 397,717 account-number rows / 197 proxy positives.
Four-minus-single AP is +0.039945, conditional paired-bootstrap 95% interval
[0.019328, 0.059675]; every seed improves, meeting the frozen AP comparison
criterion. Hits@100 gain is +5 [2,11]. Rule B has AP 0.001500 and no hits@100;
200 random rankings average AP 0.000516 and 0.035 hits@100.

**The zero-positive-loss data gate did not pass.** Ambiguity exclusion removes
2,127 otherwise eligible rows, including one of 198 candidate positives. Number
81792A440 occurs at banks 125957 and 211096 and qualifies through SCATTER-GATHER.
Poom authorized evaluating the unchanged retained cohort after that audit and
before any November predictions. This is a disclosed coverage exception, not a
claim that the gate passed or the excluded population is unimportant.

Results support adding these snapshots on this retained synthetic proxy test.
They do not isolate positive count or establish SMOTE superiority: both arms
use SMOTE, and time coverage, repeated accounts, negatives and oversampling
multiplier also differ. The model still misses 165/197 positives at 100 reviews
and 9/12 sparse positives. Conditional account bootstrap fixes models/class
counts and omits training/selection and graph/time uncertainty. Accounts can
repeat across time; labels are synthetic proxies, not confirmed mules. The
November test is now used and must not support further tuning as an untouched
holdout. Small, September and Calendar validation outputs remain unchanged.

Details: [test report](hi_large_calendar_test.md),
[evidence manifest](hi_large_calendar_test_evidence/manifest.json), and
[coverage decision](../docs/hi_large_calendar_test_coverage_decision.md).
