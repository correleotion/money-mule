# HI-Large September: review before test

Plan B selected by Poom on 2026-10-27, after validation and before test scoring. Test observation Sep 5-8 / label Sep 10, 2022; C remains separate. Original train, preprocessing, FX, model settings and seeds are retained.

| snapshot | rows | positives | ambiguous_account_numbers | excluded_eligible_rows | excluded_eligible_positives | excluded_high_flow_accounts |
| --- | --- | --- | --- | --- | --- | --- |
| train | 407676 | 222 | 16496 | 849 | 0 | 5 |
| validation | 297155 | 209 | 16496 | 395 | 0 | 2 |
| test | 296450 | 189 | 16496 | 424 | 0 | 3 |

The conservative zero-positive-loss coverage gate is met for this retained proxy cohort.

Excluded accounts and P99 high-flow flags: `data/processed/hi_large_september/excluded_eligible_accounts.csv`, `excluded_high_flow_accounts.csv`, and `ambiguous_bank_accounts.csv`. Amounts may merge several banks; flags do not establish bank-specific importance. Zero positive loss does not establish unbiased negative/unknown coverage or Large Dataset Gate 10/10.

## Validation baselines and reproduced models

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

## Six original sparse positives

| account_id | external_transaction_count | mean_score | mean_rank_min | mean_rank_max | top100_score_boundary | qualifying_typologies |
| --- | --- | --- | --- | --- | --- | --- |
| 8001A4570 | 2 | 0.0623282 | 6908 | 6908 | 0.164242 | STACK |
| 80856C830 | 2 | 0.00285989 | 252102 | 252102 | 0.164242 | STACK |
| 8093AF8D0 | 3 | 0.0816714 | 2244 | 2244 | 0.164242 | CYCLE |
| 80AFBB1D0 | 3 | 0.0138123 | 136451 | 136451 | 0.164242 | GATHER-SCATTER |
| 810A69D30 | 2 | 0.0933924 | 1245 | 1245 | 0.164242 | CYCLE |
| 8123B03A0 | 3 | 0.0439512 | 43671 | 43671 | 0.164242 | CYCLE |

All six are below the Top-100 score boundary; their exclusion is not a boundary-tie artifact. Per-seed ranks and raw feature values are in the full review CSV. Top absolute SHAP contributions are in sparse_positive_shap.csv; additivity was verified. Attribution explains scores, not causal reasons for money-mule behavior.

## Seed stability

| seed_a | seed_b | spearman_rank | top100_with_ties_a | top100_with_ties_b | overlap_with_ties | jaccard_with_ties |
| --- | --- | --- | --- | --- | --- | --- |
| 42 | 43 | 0.888659 | 100 | 100 | 70 | 0.538462 |
| 42 | 44 | 0.883283 | 100 | 100 | 68 | 0.515152 |
| 43 | 44 | 0.887765 | 100 | 100 | 66 | 0.492537 |

Ledger checks independently reproduce validation inbound/outbound counts and total flow from raw observation rows. Reference hashes and full-vector validation reproduction records are saved. This document is a pre-test review; it contains no test scores.
