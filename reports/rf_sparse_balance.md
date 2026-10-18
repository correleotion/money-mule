# Same E3 Random Forest: class weight vs SMOTE — 2026-10-18

**Step 1 gives a partial operational improvement, not a full success.** Class
weight 5 reduces sparse false positives in validation Top 100 from **57 to 50**,
with the same **12 positives** and all **3 sparse positives** retained. However,
total false positives remain **88**, and AP is slightly lower, not higher.
No candidate passes all predeclared success criteria. The frozen main model and
its already-reported test result are unchanged; this is validation-only follow-up.

## Controlled design

Only imbalance handling changes: same E3 67-column inputs, labels, original train
population, imputation/scaling and Random Forest configuration (300 trees,
min_samples_leaf=5, max_features=sqrt). Seeds 42/43/44 are identical across arms.
Class weights are {negative: 1, positive: 1/5/10/50}; no SMOTE is applied to these
arms. The reference uses SMOTE to 2,250 positive rows with class weight 1.

Sparse means <=3 external incoming + outgoing transactions in the observation
window. Counts come from raw feature CSVs joined to NPZ account IDs, not from
standardized feature values. Train has 7 sparse positives / 12,873 sparse negatives;
validation has 3 / 1,657. Train/validation positives remain 45/52.

All 15 fits completed. The SMOTE reference reproduces the recorded **12 hits /
57 sparse FP** in Top 100 and **8 hits / 16 sparse FP** in Top 25. Point metrics
below use the mean prediction score across the three seeds, not mean per-seed
metrics. Top-K composition uses expected counts within boundary ties.

## Results

| Arm | AP | Hits@25 | Sparse FP@25 | Hits@100 | Total FP@100 | Sparse FP@100 | Sparse TP@100 |
|---|---:|---:|---:|---:|---:|---:|---:|
| SMOTE 2,250 reference | 0.096537 | 8 | 16 | 12 | 88 | 57 | 3 |
| Class weight 1 | 0.093536 | 7 | 15 | 12 | 88 | 64 | 3 |
| Class weight 5 | 0.096355 | 8 | 11 | 12 | 88 | 50 | 3 |
| Class weight 10 | 0.090537 | 8 | 11 | 11 | 89 | 54 | 3 |
| Class weight 50 | 0.071018 | 7 | 11 | 10 | 90 | 54 | 3 |

Weight 5 reduces sparse FP by 7 (12.3%) in Top 100 and by 5 (31.3%) in Top 25.
It does not reduce total FP at either capacity: other, non-sparse negative
accounts replace them. Weight 1 makes sparse FP worse; weights 10/50 lose hits.

The three originally investigated false positives remain high ranked with
weight 5, so their ranking failure is not resolved:

| Account | Label | Window transactions | Reference rank | Weight-5 rank |
|---|---:|---:|---:|---:|
| 805D13150 | 0 | 3 | 1 | 9 |
| 809EC36F0 | 0 | 2 | 2 | 4 |
| 80FDBF100 | 0 | 2 | 3 | 10 |
| 812A09D40 | 1 | 22 | 4 | 7 |

These observations do not prove the previously proposed causal mechanism about
SMOTE amplifying sparse examples. Weighting and the magnitude of class emphasis
also differ; even matching weight 50 to 2,250 effective positive mass does not
match the synthetic feature geometry or leaf sample counts of SMOTE.

## Paired bootstrap and success criteria

500 paired, class-stratified validation-account draws (seed 42), conditional on
the frozen score ensembles. The same draws are used for all five arms. Intervals
exclude training/selection uncertainty and graph/time dependence. Four candidate
comparisons are exploratory; intervals are not multiplicity-adjusted.

Weight 5 minus SMOTE:

| Metric | Point difference | Conditional 95% interval |
|---|---:|---|
| AP | -0.000182 | -0.058674 to +0.052573 |
| Hits@100 | 0 | 0 to 0 |
| Sparse FP@100 | -7 | -17.525 to +3 |
| Sparse FP@25 | -5 | -10 to 0 |

The AP and sparse-FP@100 intervals cross zero. The [0,0] hits difference is a
paired conditional result for these frozen scores, not certainty about future
performance or a claim that absolute hits have no uncertainty.

The original item-43 rule was retained: sparse FP@100 below 57, hits@100 at least
12, AP improves in every seed, and the paired AP interval is entirely positive.
Weight 5 passes only the point operational criteria. No weight improves AP in
every seed, and no paired AP interval excludes zero on the positive side.
Thus **no evidence of a full improvement under the predeclared rule**.

## Reproduction and verification

```powershell
.venv\Scripts\python.exe -m src.models.rf_sparse_balance
```

Config: `configs/rf_sparse_balance.yml`. Notebook:
`notebooks/08_rf_sparse_balance.ipynb`. Outputs are gitignored under
`data/processed/rf_sparse_balance/`; re-running replaces the main output files.
They include population checks, per-seed/ensemble metrics, prediction NPZs,
paired draws, intervals, differences, success flags and version/input hashes.

Full suite: **61 passed** (three existing SHAP pending-deprecation warnings).
New tests cover tie-order invariance, sparse group accounting, paired identical
arms, all success gates, raw-count ID/label alignment and complete execution
without any test input file. Real-data score files and metrics were read back.

No test data was loaded, no existing main-model config was changed, and no
feature fix, train-2 or HI-Medium/Large download was performed. Step 2 remains
the next proposed experiment: improve the reliability of share/rate/gap features
for <=3-transaction accounts, while preserving sparse positives and evaluating
on validation only. Do not replace the main result with this partial finding.

Update 2026-10-19: step 2 has now been completed; both feature-masking variants
worsen ranking. See `reports/rf_sparse_features.md`. The step-1 results above
are unchanged.
