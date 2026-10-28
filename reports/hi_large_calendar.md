# HI-Large calendar validation (Plan C)

Frozen October 20 protocol, executed after September Plan B. One versus four training snapshots; common October 10, 2022 validation label day. Reserved November 4 test: no feature table, label counts or model scores computed. Original Small, September B and August results retained.

Train labels Sep 5/12/19/26; validation observation Oct 5-8, label Oct 10. Option B/E with ambiguity exclusion; 67 features, first-train-only FX, train-arm-only median/scaling, SMOTE target 2,250, RF 300 trees / leaf 5 / sqrt, seeds 42/43/44. All eligible negatives retained. Disk-backed allocation and bounded RF concurrency (up to eight jobs, four when memory is low) limit memory without changing the recipe.

## Snapshot populations and exclusions

| snapshot | rows | positives | sparse_positives | excluded_eligible_rows | excluded_eligible_positives |
| --- | --- | --- | --- | --- | --- |
| train | 501690 | 214 | 15 | 10097 | 0 |
| train_2 | 371025 | 214 | 15 | 826 | 0 |
| train_3 | 403418 | 218 | 16 | 848 | 0 |
| train_4 | 369849 | 183 | 16 | 803 | 0 |
| validation | 372099 | 232 | 13 | 794 | 0 |

## Training arms

| arm | rows | positives | unique_accounts | unique_positive_accounts | repeated_account_rows | negative_rows | synthetic_positive_rows | smote_multiplier | resampled_positive_fraction |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| single | 501690 | 214 | 501690 | 214 | 0 | 501476 | 2036 | 10.514 | 0.00446671 |
| four | 1645982 | 829 | 623916 | 759 | 1022066 | 1645153 | 1421 | 2.71411 | 0.00136579 |

Repeated accounts are account-time observations, not independent new accounts.

## Common validation results

The _mean rows evaluate seed-averaged scores, not the arithmetic mean of per-seed AP values.

| model | seed | pr_auc_ap | hits_at_25 | hits_at_50 | hits_at_100 | precision_at_100 | recall_at_100 | lift_at_100 | sparse_true_positives_at_100 | sparse_false_positives_at_100 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rule_B | -1 | 0.0022741 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| random | 0 | 0.000660118 | 0.02 | 0.05 | 0.075 | 0.00075 | 0.000323276 | 1.20291 | - | - |
| single | 42 | 0.104873 | 18 | 23 | 28 | 0.28 | 0.12069 | 449.085 | 2 | 31 |
| single | 43 | 0.105345 | 17 | 25 | 27 | 0.27 | 0.116379 | 433.046 | 2 | 31 |
| single | 44 | 0.101606 | 18 | 22 | 26 | 0.26 | 0.112069 | 417.007 | 2 | 37 |
| single_mean | -1 | 0.106495 | 18 | 23 | 27 | 0.27 | 0.116379 | 433.046 | 2 | 32 |
| four | 42 | 0.145755 | 24 | 32 | 33 | 0.33 | 0.142241 | 529.279 | 4 | 11 |
| four | 43 | 0.141506 | 21 | 32 | 35 | 0.35 | 0.150862 | 561.356 | 4 | 18 |
| four | 44 | 0.142747 | 22 | 32 | 34 | 0.34 | 0.146552 | 545.317 | 4 | 15 |
| four_mean | -1 | 0.14717 | 23 | 33 | 34 | 0.34 | 0.146552 | 545.317 | 4 | 12 |

Primary AP delta (four minus one): 0.04067438; conditional 95% CI [0.01928401, 0.06397361]. AP improves in every seed: True. Frozen improvement criterion: met.

| variant | reference | metric | estimate | lower_95 | upper_95 |
| --- | --- | --- | --- | --- | --- |
| four_mean | single_mean | pr_auc_ap | 0.0406744 | 0.019284 | 0.0639736 |
| four_mean | single_mean | hits_at_25 | 5 | 0 | 8.525 |
| four_mean | single_mean | precision_at_25 | 0.2 | 0 | 0.341 |
| four_mean | single_mean | recall_at_25 | 0.0215517 | 0 | 0.0367457 |
| four_mean | single_mean | lift_at_25 | 320.775 | 0 | 546.921 |
| four_mean | single_mean | hits_at_50 | 10 | 4 | 14 |
| four_mean | single_mean | precision_at_50 | 0.2 | 0.08 | 0.28 |
| four_mean | single_mean | recall_at_50 | 0.0431034 | 0.0172414 | 0.0603448 |
| four_mean | single_mean | lift_at_50 | 320.775 | 128.31 | 449.085 |
| four_mean | single_mean | hits_at_100 | 7 | 1 | 14 |
| four_mean | single_mean | precision_at_100 | 0.07 | 0.01 | 0.14 |
| four_mean | single_mean | recall_at_100 | 0.0301724 | 0.00431034 | 0.0603448 |
| four_mean | single_mean | lift_at_100 | 112.271 | 16.0387 | 224.542 |

Four-snapshot arm versus Rule B:

| variant | reference | metric | estimate | lower_95 | upper_95 |
| --- | --- | --- | --- | --- | --- |
| four_mean | rule_B | pr_auc_ap | 0.144896 | 0.0982262 | 0.19139 |
| four_mean | rule_B | hits_at_25 | 23 | 17 | 25 |
| four_mean | rule_B | precision_at_25 | 0.92 | 0.68 | 1 |
| four_mean | rule_B | recall_at_25 | 0.0991379 | 0.0732759 | 0.107759 |
| four_mean | rule_B | lift_at_25 | 1475.57 | 1090.63 | 1603.88 |
| four_mean | rule_B | hits_at_50 | 33 | 23 | 40 |
| four_mean | rule_B | precision_at_50 | 0.66 | 0.46 | 0.8 |
| four_mean | rule_B | recall_at_50 | 0.142241 | 0.0991379 | 0.172414 |
| four_mean | rule_B | lift_at_50 | 1058.56 | 737.783 | 1283.1 |
| four_mean | rule_B | hits_at_100 | 34 | 25 | 44.525 |
| four_mean | rule_B | precision_at_100 | 0.34 | 0.25 | 0.44525 |
| four_mean | rule_B | recall_at_100 | 0.146552 | 0.107759 | 0.191918 |
| four_mean | rule_B | lift_at_100 | 545.317 | 400.969 | 714.125 |

## Train-label permutation diagnostic

| permutation_seed | model_seed | pr_auc_ap | hits_at_100 | recall_at_100 |
| --- | --- | --- | --- | --- |
| 1001 | 42 | 0.00129733 | 1 | 0.00431034 |
| 1002 | 42 | 0.00122135 | 1 | 0.00431034 |
| 1003 | 42 | 0.00110163 | 0 | 0 |
| 1004 | 42 | 0.00117621 | 0 | 0 |
| 1005 | 42 | 0.00133487 | 0 | 0 |

Actual seed-42 AP 0.14575550 exceeds 5/5 shuffle APs. Five shuffles are a negative control, not a formal significance test or proof of no leakage.

## Interpretation limits

The controlled comparison adds training snapshots; it does not isolate positive count from repeated accounts, negative count or temporal coverage. Holding the absolute SMOTE target at 2,250 also changes the oversampling multiplier and resampled class proportion between arms; these are reported with the training populations. Sparse here means <=4 external observation transactions, as frozen for C; B uses <=3 and a different validation period. Do not infer gains by comparing B and C AP directly. Conditional class-stratified account bootstrap fixes models and class counts, omitting training/selection uncertainty and time/network dependence. Proxy negatives use full-period pattern membership. Scores are synthetic proxy rankings, not calibrated real-world risk probabilities. Ambiguous/unlabeled accounts are outside the evaluation population. The signed 40-attempt human audit is reports/hi_large_human_audit_sample.csv; the original ZIP checklist remains unsigned. This experiment does not establish Large Dataset Gate 10/10. November test remains reserved pending a separate decision.

Aggregate metrics, bootstrap draws/intervals, fit checkpoints and provenance are exported to `reports/hi_large_calendar_evidence/` for review without refitting. No raw transactions, feature tables, model binaries or full account score vectors are included in that small evidence bundle.
