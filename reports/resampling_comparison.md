# Positive bootstrap vs SMOTE — 2026-10-13

First validation-only experiment using 33 transaction features and L2 Logistic
Regression. The notebook-generated inputs have 141,366 train rows (45 positive)
and 82,412 validation rows (52 positive). Test was not loaded or evaluated.
Labels are Option-E proxies; performance is against those proxies, not independently
confirmed money-mule outcomes.

Bootstrap means positive sampling with replacement using RandomOverSampler,
not bootstrap confidence intervals. Both samplers retain all 141,321 negatives
and increase positive rows to either 450 or 2,250. Synthetic/repeated rows do not
increase the number of real observed positive accounts beyond 45.

## Experiment design

- Original train-fitted median imputation and scaling, followed by train-only
  sampling. Validation remains unchanged.
- No class weights. C grid: 0.01, 0.1, 1.0 for every method.
- Seeds: 42, 43, 44. SMOTE k_neighbors: 5. Solver: liblinear, max_iter: 2,000.
- 45 fits: 9 baseline, 18 bootstrap, 18 SMOTE.
- Select configurations by mean validation average precision (AP). AP is the
  project PR-AUC convention here, not trapezoidal precision-recall area.
- Final model uses seed 42, fixed before scoring; seeds are not selected by score.
- sklearn 1.9.1; imbalanced-learn 0.14.2.

## Results

Best configuration per method by mean validation AP:

| Method | Positive rows after sampling | C | Mean AP | Seed SD | Precision@100 | Recall@100 |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 45 | 0.01 | 0.003435 | 0.000000 | 0 | 0 |
| Positive bootstrap | 2,250 | 1.0 | 0.003516 | 0.000105 | 0 | 0 |
| SMOTE | 2,250 | 1.0 | 0.003680 | 0.000077 | 0 | 0 |

All 45 configurations/seeds have zero positive hits at K=25, 50 and 100.
SMOTE has slightly higher AP, but this does not demonstrate a useful improvement
at the planned investigation capacities or statistical superiority. Seed SD is
sampling/solver variability, not a confidence interval. Baseline seed stability
does not establish generalization across time or datasets.

SMOTE interpolation can violate count/ratio feature constraints. The saved model
expects already preprocessed inputs from notebook 03, not raw transaction rows.
Do not interpret its predict_proba output as calibrated operational risk.

## Reproduction and next work

Run `notebooks/05_resampling_comparison.ipynb`, or from the repository root:

```powershell
.venv\Scripts\python.exe -m src.models.train
```

Settings: `configs/resampling.yml`. Full metrics, selected model and metadata are
gitignored under `data/processed/resampling_comparison/`; re-running replaces them.
The selected saved model was read back and its validation scores reproduced.

Next compare temporal/behavioral and graph feature sets, L1/L2 and the proposed
additional train snapshot using validation only. Label-shuffle checks, uncertainty
intervals, other model families and final frozen test evaluation remain pending.
Do not use test results to choose sampling targets, features or hyperparameters.

During verification, the local full-period `HI-Small_proxy_labels.csv` was found
to predate the self-transfer correction (399,454 negative/unknown). It is not the
modeling snapshot label source. A backup was retained under data/processed and
the table regenerated with the current label builder; modeling inputs were not
changed by this refresh.

Verification: full suite **34 passed** on the local data after the refresh.
Tests include known ranking metrics, sampling reproducibility, unchanged negatives,
exact positive targets and a complete small-data comparison without any test file.
Real-data readback checks confirmed all 45 runs and reproduced the saved scores.
