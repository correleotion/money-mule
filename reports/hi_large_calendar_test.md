# HI-Large Calendar November test

Authorized holdout evaluation on November 14, 2026. Observation October 30-November 2, 2022; embargo November 3; labels November 4. Uses the six saved Calendar models and their train-only preprocessing, with no refitting or tuning on test. All six validation score vectors were reproduced before test extraction (absolute tolerance 1e-12).

On November 15, 2026, after the pre-score coverage audit and before any November predictions, Poom explicitly authorized proceeding on the retained cohort with disclosure. **The zero-positive-loss data gate is not met:** 2,127 otherwise eligible account-number rows were excluded, including one of 198 proxy-positive rows (197 retained). The excluded number 81792A440 belongs to two banks. The original exclusion policy, models, preprocessing and AP comparison criterion were retained. This is a documented coverage exception, not evidence that the data gate passed.

## Test population

| rows | positives | negatives | feature_count | sparse_positives | excluded_eligible_rows | excluded_eligible_positives |
| --- | --- | --- | --- | --- | --- | --- |
| 397717 | 197 | 397520 | 67 | 12 | 2127 | 1 |

## Frozen-arm results

| model | pr_auc_ap | hits_at_25 | hits_at_50 | hits_at_100 | precision_at_100 | recall_at_100 | lift_at_100 | sparse_true_positives_at_100 | sparse_false_positives_at_100 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rule_B | 0.00150013 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| single_mean | 0.110177 | 17 | 21 | 27 | 0.27 | 0.137056 | 545.094 | 2 | 70 |
| four_mean | 0.150122 | 22 | 26 | 32 | 0.32 | 0.162437 | 646.038 | 3 | 49 |
| random | 0.000515895 | 0.005 | 0.02 | 0.035 | 0.00035 | 0.000177665 | 0.706604 | - | - |

Mean arms evaluate averaged account scores across seeds, not averaged per-seed AP. Sparse means <=4 external observation transactions.

## Primary comparison

Four minus single AP: 0.03994514, conditional 95% CI [0.01932795, 0.05967454]. All three seed pairs improve: True. Frozen improvement criterion met: True.

| variant | reference | metric | estimate | lower_95 | upper_95 |
| --- | --- | --- | --- | --- | --- |
| four_mean | single_mean | pr_auc_ap | 0.0399451 | 0.0193279 | 0.0596745 |
| four_mean | single_mean | hits_at_25 | 5 | 1 | 9 |
| four_mean | single_mean | hits_at_50 | 5 | -0.525 | 9 |
| four_mean | single_mean | hits_at_100 | 5 | 2 | 11 |
| four_mean | single_mean | recall_at_100 | 0.0253807 | 0.0101523 | 0.0558376 |

## Per-seed results

| model | pr_auc_ap | seed | hits_at_100 | recall_at_100 |
| --- | --- | --- | --- | --- |
| rule_B | 0.00150013 | -1 | 0 | 0 |
| single | 0.120411 | 42 | 28 | 0.142132 |
| single | 0.105946 | 43 | 26 | 0.13198 |
| single | 0.0975863 | 44 | 24 | 0.121827 |
| single_mean | 0.110177 | -1 | 27 | 0.137056 |
| four | 0.143799 | 42 | 29 | 0.147208 |
| four | 0.151171 | 43 | 34 | 0.172589 |
| four | 0.1409 | 44 | 31 | 0.15736 |
| four_mean | 0.150122 | -1 | 32 | 0.162437 |
| random | 0.000515895 | 0 | 0.035 | 0.000177665 |

## Limits

Synthetic proxy labels are not confirmed money mules. Results cover the retained eligible cohort; ambiguous and unlabeled accounts are excluded. Negative eligibility uses full-period pattern membership. Accounts can repeat across time; this is not an unseen-account test. Four snapshots change negatives, positives, recency, repeated accounts and the SMOTE multiplier together. Both trained arms use SMOTE; this does not compare against plain RF. The 500 paired class-stratified account draws fix models/class counts and omit training, selection and network/time dependence. No full Large Dataset Gate claim is made. The November test is now used and must not be treated as untouched for later tuning.

Protocol: [frozen evaluation plan](../docs/hi_large_calendar_test_protocol.md). Historical Calendar validation, September and Small outputs were retained.
