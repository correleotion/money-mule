# HI-Large September Plan B completion

Plan selected by Poom on 2026-10-27 after September validation and before test scoring. Train Sep 1-4 / label Sep 6; validation Sep 3-6 / label Sep 8; test Sep 5-8 / label Sep 10 (2022). Original train-only FX/preprocessing; RF 300 trees, leaf 5, sqrt; SMOTE target 2,250; seeds 42/43/44. All six reconstructed model/seed validation score vectors reproduced the saved September reference within 1e-12 before test scoring. Small and original Large artifacts were retained; Plan C was not run.

## Data coverage

| snapshot | rows | positives | ambiguous_account_numbers | excluded_eligible_rows | excluded_eligible_positives | excluded_high_flow_accounts |
| --- | --- | --- | --- | --- | --- | --- |
| train | 407676 | 222 | 16496 | 849 | 0 | 5 |
| validation | 297155 | 209 | 16496 | 395 | 0 | 2 |
| test | 296450 | 189 | 16496 | 424 | 0 | 3 |

Ambiguous account numbers remain excluded. Zero lost eligible proxy positives is the conservative scoring gate; excluded negative/unknown and high-flow account numbers are still coverage limitations, not proof of unimportant accounts. High-flow amounts may merge several banks. Bank identities and excluded rows are in the companion CSVs. Human audit: 40 agreements; no claim of automated Large Dataset Gate 10/10.

## September validation

| arm | seed | pr_auc_ap | hits_at_100 | recall_at_100 |
| --- | --- | --- | --- | --- |
| random | 0 | 0.000754528 | 0.095 | 0.000454545 |
| baseline | 42 | 0.162916 | 36 | 0.172249 |
| baseline | 43 | 0.168829 | 37 | 0.177033 |
| baseline | 44 | 0.158784 | 35 | 0.167464 |
| baseline_mean | -1 | 0.169319 | 36 | 0.172249 |
| smote_2250 | 42 | 0.168117 | 36 | 0.172249 |
| smote_2250 | 43 | 0.171778 | 38 | 0.181818 |
| smote_2250 | 44 | 0.185489 | 40 | 0.191388 |
| smote_2250_mean | -1 | 0.179409 | 38 | 0.181818 |
| rule_B | -1 | 0.00222423 | 0 | 0 |

The original six sparse positives (external observation count <=3) are reviewed below; per-seed ranks, raw features and top absolute SHAP contributions are saved separately. SHAP explains model scores, not causal mechanisms or calibrated real-world risk.

| account_id | external_transaction_count | mean_score | mean_rank_min | mean_rank_max | top100_score_boundary | qualifying_typologies |
| --- | --- | --- | --- | --- | --- | --- |
| 8001A4570 | 2 | 0.0623282 | 6908 | 6908 | 0.164242 | STACK |
| 80856C830 | 2 | 0.00285989 | 252102 | 252102 | 0.164242 | STACK |
| 8093AF8D0 | 3 | 0.0816714 | 2244 | 2244 | 0.164242 | CYCLE |
| 80AFBB1D0 | 3 | 0.0138123 | 136451 | 136451 | 0.164242 | GATHER-SCATTER |
| 810A69D30 | 2 | 0.0933924 | 1245 | 1245 | 0.164242 | CYCLE |
| 8123B03A0 | 3 | 0.0439512 | 43671 | 43671 | 0.164242 | CYCLE |

Validation seed stability (Top 100 includes all boundary ties):

| seed_a | seed_b | spearman_rank | top100_with_ties_a | top100_with_ties_b | overlap_with_ties | jaccard_with_ties |
| --- | --- | --- | --- | --- | --- | --- |
| 42 | 43 | 0.888659 | 100 | 100 | 70 | 0.538462 |
| 42 | 44 | 0.883283 | 100 | 100 | 68 | 0.515152 |
| 43 | 44 | 0.887765 | 100 | 100 | 66 | 0.492537 |

## One-shot test

| arm | seed | pr_auc_ap | hits_at_100 | precision_at_100 | recall_at_100 | lift_at_100 | sparse_positives | sparse_recall_at_100 | sparse_true_positives_at_100 | sparse_false_positives_at_100 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rule_B | -1 | 0.00235541 | 0 | 0 | 0 | 0 | 10 | 0 | 0 | 0 |
| baseline_mean | -1 | 0.126833 | 28 | 0.28 | 0.148148 | 439.185 | 10 | 0 | 0 | 0 |
| smote_2250_mean | -1 | 0.113826 | 20 | 0.2 | 0.10582 | 313.704 | 10 | 0 | 0 | 1 |
| baseline | 42 | 0.124497 | 28 | 0.28 | 0.148148 | 439.185 | 10 | 0 | 0 | 0 |
| baseline | 43 | 0.11883 | 25 | 0.25 | 0.132275 | 392.13 | 10 | 0 | 0 | 0 |
| baseline | 44 | 0.125676 | 27 | 0.27 | 0.142857 | 423.5 | 10 | 0 | 0 | 0 |
| smote_2250 | 42 | 0.113462 | 23 | 0.23 | 0.121693 | 360.759 | 10 | 0 | 0 | 1 |
| smote_2250 | 43 | 0.11573 | 20 | 0.2 | 0.10582 | 313.704 | 10 | 0 | 0 | 2 |
| smote_2250 | 44 | 0.104625 | 20 | 0.2 | 0.10582 | 313.704 | 10 | 0 | 0 | 1 |
| random | 0 | 0.000697441 | 0.08 | 0.0008 | 0.00042328 | 1.25481 | 10 | - | - | - |

Primary SMOTE seed-mean AP minus Rule B: 0.11147032, conditional 95% CI [0.07091877, 0.16185337]. The frozen positive-lower-bound criterion is met.

Supporting SMOTE minus baseline RF AP: -0.01300698, conditional 95% CI [-0.03537000, 0.00463456].

500 paired class-stratified account bootstraps, seed 42; random baseline averages 200 rankings, seed 0. Intervals condition on scores/class counts and omit training/selection uncertainty and graph/time dependence. Sparse metrics have very small positive denominators. Nearby overlapping observation windows, synthetic Option-B/E labels, and use of full-period pattern membership for negative/unknown eligibility limit deployment conclusions. The model evaluates the retained eligible cohort, not all accounts. Test is not reused for tuning. C remains a separately considered one-versus-four-snapshot experiment; November test stays reserved.
