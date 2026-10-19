# HI-Large E3 RF experiment — 2026-10-19

**Real-data execution is complete. Large has the strongest point AP and Top-100
precision among these three dataset runs. This does not establish that training
on a larger dataset caused improvement, or that sparse-account detection is
solved. All six sparse validation positives are outside Top 100 in every arm.**

Run: `data/processed/hi_large_experiment/20261019_031756_011235/`.
Notebook: `notebooks/11_hi_large_experiment.ipynb`. Completed 12 fits, four score
ensembles and 500 paired validation-account draws per arm. Manifest status is
`experiment_complete`; `test_evaluated` is false. No retraining or test evaluation
was performed during this review.

## Data and fixed design

The source scan reports 179,702,229 transactions, 2,099,541 account numbers,
16,467 attempts, and 16,496 account numbers shared across banks. Those ambiguous
numbers are excluded under the existing label policy. Their count is far higher
than Medium's 24 and warrants label/data audit; its effect on the apparent
performance difference has not been quantified.

| Split | Rows | Positive | Negative | Sparse positive | Sparse negative |
|---|---:|---:|---:|---:|---:|
| Train | 407,676 | 222 | 407,454 | 10 | 34,492 |
| Validation | 297,155 | 209 | 296,946 | 6 | 6,865 |

Large has **fewer original training positives than Medium (222 vs 247)** and
fewer modeled train accounts (407,676 vs 562,984), despite its larger source.
Only four-day observation windows generate X; the entire 179.7M source is not
used as one training window. The selected September windows occur after Large's
August start, whereas Small/Medium are near their dataset starts. Population,
temporal phase, prevalence and typology mix remain confounded with source size.

Same Option E and calendar windows: train observation Sep 1–4, label Sep 6;
validation observation Sep 3–6, label Sep 8; one embargo day each. E3 has 67
features. RF: 300 trees, leaf 5, sqrt; seeds 42/43/44; train-only FX, median
imputation, scaling and resampling. Synthetic target 2,250 means about 10.1x
original positives, versus 9.1x in Medium and 50x in Small. Class emphasis is
not matched across datasets. Main model and original HI-Small Test are unchanged.

## Large validation results

Point metrics use seed-averaged scores and tie-neutral Top-K counts.

| Arm | AP | Hits@25 | Hits@100 | Total FP@100 | Sparse FP@100 | Sparse TP@100 |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 0.169319 | 24 | 36 | 64 | 1 | 0 |
| Positive bootstrap to 2,250 | 0.148564 | 23 | 34 | 66 | 2 | 0 |
| SMOTE to 2,250 | 0.179409 | 24 | 38 | 62 | 5 | 0 |
| Class weight 5 | 0.171163 | 24 | 36 | 64 | 2 | 0 |

SMOTE has the best point AP and hits, but increases sparse FP compared with the
Large baseline (1 -> 5). Baseline already ranks nonsparse positives strongly.
The low number of sparse errors compared with other datasets coincides with
zero retrieval of sparse positives. Sparse-positive Recall@100 is 0/6 for all
four arms, compared with 3/3 for Small SMOTE and 9/24 for Medium SMOTE. These
small, different cohorts should not be treated as a controlled causal comparison.

## Within-Large uncertainty

Candidate minus baseline, 500 paired class-stratified account bootstrap draws:

| Arm | AP difference (conditional 95% interval) | Hits@100 difference (interval) | Sparse FP@100 difference (interval) |
|---|---|---|---|
| Positive bootstrap | -0.020755 [-0.034892, -0.009271] | -2 [-6, 0] | +1 [0, +3] |
| SMOTE | +0.010090 [-0.009371, +0.028675] | +2 [-2, +6] | +4 [0, +9] |
| Class weight 5 | +0.001845 [-0.005050, +0.008192] | 0 [-3, +2] | +1 [0, +3] |

SMOTE AP improves in every seed, but its paired interval crosses zero. Class
weight 5 also lacks an entirely positive AP interval and does not improve AP in
every seed. Bootstrap lowers AP in every seed and its conditional AP interval
is entirely negative. No resampling/weighting arm establishes a positive AP
gain under the positive-lower-bound rule relative to the Large baseline.

Intervals condition on frozen scores and exclude training/selection uncertainty
and account network/time dependence. Comparisons are exploratory and not
multiplicity-adjusted. No paired inference is made between different datasets.

## Descriptive cross-dataset comparison: RF + SMOTE

| Dataset | Validation positive | AP | Hits@100 | Precision@100 | Recall@100 | Sparse FP@100 |
|---|---:|---:|---:|---:|---:|---:|
| Small | 52 | 0.096537 | 12 | 12% | 23.08% | 57 |
| Medium | 203 | 0.111098 | 30 | 30% | 14.78% | 48 |
| Large | 209 | 0.179409 | 38 | 38% | 18.18% | 5 |

At approximately the same 0.1% review fraction:

| Dataset | Review K | Hits | Precision | Recall | Sparse FP |
|---|---:|---:|---:|---:|---:|
| Small | 83 | 12 | 14.46% | 23.08% | 50 |
| Medium | 328 | 41 | 12.50% | 20.20% | 110 |
| Large | 298 | 45 | 15.10% | 21.53% | 12 |

Large has the highest point precision at both capacities, but not the highest
recall at an equal review fraction. This experiment supports reporting that the
pipeline ranks the chosen Large cohort well. It does not support saying that a
larger raw file automatically improves a fixed model or solves imbalance.
Small's 57 sparse-FP / 12 hit thresholds are not Large success criteria.

## Verification and follow-up

Independently read back finite 67-column train/validation inputs and checked
population sizes, labels, unique IDs, every per-seed/ensemble metric, score
averaging, and all 2,000 bootstrap rows (297,155 accounts / 209 positives per
draw). All Medium reference manifest/metric/score hashes remain unchanged.
Frozen Medium reference: `20261019_004438_990243`.

Next useful analysis is read-only review of the six missed sparse positives,
their ranks/feature evidence and seed stability, alongside auditing the large
ambiguous-account exclusion count. Complete the Large human audit and remaining
dataset-gate checks before stronger conclusions. Keep dataset selection and
new experiments separate from the already-used Small Test result. No commits
or changes to the user's saved notebook outputs were made in this review.
