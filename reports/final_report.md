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
[pre-test review](hi_large_september_pretest.md). Plan C was not run. Its
one-versus-four-snapshot comparison on a common October validation remains a
separate way to study added training snapshots; the B test does not establish
that more snapshots will help. November test remains reserved.
