# Sparse-account feature reliability experiment — 2026-10-19

**The proposed feature fix worsens validation ranking. Neither candidate should
replace the frozen main model.** Masking 11 columns increases sparse false
positives in Top 100 from 57 to 79; adding a sparse indicator increases them to
81. Hits fall from 12 to 11/10. This is a supplementary validation experiment;
the previously reported test result remains unchanged.

## Fixed design

Step 2 follows the class-weight experiment in `reports/rf_sparse_balance.md`.
The primary comparison was specified before fitting: original E3 features versus
masking unreliable sparse-account columns. A secondary, predeclared arm adds a
sparse indicator. All three use RF (300 trees, min_samples_leaf=5,
max_features=sqrt), class weight 1, SMOTE to 2,250 positives, k_neighbors=5, and
seeds 42/43/44. All nine fits completed. No adaptive hyperparameter search was
performed after observing the results.

Sparse means <=3 external incoming + outgoing transactions during the observation
window. For those accounts, replace these 11 raw feature values with missing:

- Seven `format_share_*` columns.
- `new_counterparty_rate`.
- `mean_inter_arrival`, `median_inter_arrival`, `min_inter_arrival`.

Apply this rule to train and validation before fitting median imputation and
StandardScaler on train only. The original/masked arms have 67 columns; the
indicator arm has 68. All accounts remain. The indicator is a numeric feature;
ordinary SMOTE can interpolate it to fractional values in synthetic rows. This
arm therefore tests that specific RF/SMOTE pipeline, not categorical SMOTENC.

Populations and labels are unchanged: train 141,366 rows / 45 positives, including
7 sparse positives and 12,873 sparse negatives; validation 82,412 / 52, including
3 sparse positives and 1,657 sparse negatives. Raw CSV rows are aligned by NPZ
account IDs with count/label checks. Original train-only preprocessing reproduces
both stored NPZ matrices (tolerance 1e-10). Refit reference predictions match
step 1 to floating-point precision (maximum score difference 1.11e-16).

## Seed-averaged validation results

Metrics use the mean score across seeds, not the mean of per-seed metrics.
Top-K composition uses expected counts within boundary ties.

| Arm | AP | Hits@25 | Sparse FP@25 | Hits@100 | Total FP@100 | Sparse FP@100 | Sparse TP@100 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original | 0.096537 | 8 | 16 | 12 | 88 | 57 | 3 |
| Masked | 0.039662 | 5 | 20 | 11 | 89 | 79 | 2 |
| Masked + indicator | 0.041928 | 5 | 20 | 10 | 90 | 81 | 2 |

Both candidates reduce AP in **every seed**:

| Seed | Original AP | Masked AP | Masked + indicator AP |
|---|---:|---:|---:|
| 42 | 0.089958 | 0.041516 | 0.039825 |
| 43 | 0.110100 | 0.042964 | 0.044092 |
| 44 | 0.093970 | 0.033596 | 0.037581 |

The reviewed false-positive accounts also remain within Top 100:

| Account | Label | Transactions | Original rank | Masked rank | Masked + indicator rank |
|---|---:|---:|---:|---:|---:|
| 805D13150 | 0 | 3 | 1 | 2 | 3 |
| 809EC36F0 | 0 | 2 | 2 | 29 | 28 |
| 80FDBF100 | 0 | 2 | 3 | 12 | 8 |
| 812A09D40 | 1 | 22 | 4 | 22 | 19 |

Improving a few negative-account ranks does not improve the whole ranking. The
positive example also moves down, and one of three sparse positives leaves Top
100 in both candidates. Masking these columns is not a sufficient solution.

## Decision and interpretation

500 paired, class-stratified validation-account bootstrap draws (seed 42) give
these candidate-minus-original differences:

| Arm | Metric | Difference | Conditional 95% interval |
|---|---|---:|---|
| Masked | AP | -0.056875 | -0.133903 to -0.010361 |
| Masked | Hits@100 | -1 | -4 to 0 |
| Masked | Sparse FP@100 | +22 | +14 to +31 |
| Masked + indicator | AP | -0.054608 | -0.131451 to -0.002594 |
| Masked + indicator | Hits@100 | -2 | -6 to 0 |
| Masked + indicator | Sparse FP@100 | +24 | +17 to +32 |

AP intervals lie entirely below zero and sparse-FP intervals entirely above zero
in both arms. These intervals condition on the frozen three-seed score ensembles;
they exclude training/selection uncertainty and account network/time dependence.
Comparisons are exploratory and not multiplicity-adjusted. Treat them as local
evidence of degradation in this experiment, not a general causal conclusion.

The predeclared rule remains sparse FP@100 <57, hits@100 >=12, AP gain in every
seed, and paired AP lower-95 bound >0. Both candidates already fail the point
operational constraints and per-seed AP rule. Do not promote either arm.

This result does not prove what causes the original sparse-account errors.
Median-filled values can retain a recognizable sparse-account pattern, and
other features still expose transaction counts and behavior. These are possible
explanations, not causal findings. It also does not rule out other reliability
methods. Avoid tuning additional variants repeatedly against this validation set.

The earlier class-weight-5 result (12 hits, 50 sparse FP, AP 0.096355) remains a
partial operational finding, with no full AP evidence. The next planned avenue
is adding real training positives through train-2 under a separate supplementary
validation-only evaluation. It has not been implemented in this experiment.

## Reproduce

```powershell
.venv\Scripts\python.exe -m src.models.rf_sparse_features
```

Config: `configs/rf_sparse_features.yml`; notebook:
`notebooks/09_rf_sparse_features.ipynb`. Re-running refits nine models and replaces
outputs under gitignored `data/processed/rf_sparse_features/`: population,
per-seed/ensemble metrics, scores, preprocessing pipelines, paired bootstrap
draws/intervals/differences, success flags, and provenance metadata. The case-rank
CSV is an additional post-run review artifact. Only load trusted local joblib
files. Core feature extraction, main-model configuration, dashboard, and test
results are unchanged.

Full suite: **65 passed**, with three existing SHAP pending-deprecation warnings.
New tests cover the <=3 versus 4 transaction boundary, exact masking scope,
source/row preservation, train-only fitted statistics, invalid counts, and a
complete run without any test files. Saved real-data scores and all per-seed and
ensemble metrics were independently read back and checked. Notebook JSON and
code cells were validated.
