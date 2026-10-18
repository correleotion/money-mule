# HI-Medium E3 RF experiment — 2026-10-19

**The real-data run completed: 12 fits, four score ensembles and 500 paired
validation bootstrap draws per arm.** Saved predictions were independently read
back: IDs/labels agree with validation inputs; all per-seed and ensemble metrics
reproduce; all 2,000 bootstrap rows preserve 327,935 accounts / 203 positives.
Manifest status is `experiment_complete`, with `test_evaluated: false`.

Run: `data/processed/hi_medium_experiment/20261019_004438_990243/`.
Notebook: `notebooks/10_hi_medium_experiment.ipynb`. Real train has 562,984
accounts / 247 positives. E3 uses 67 features and the original observation /
embargo / label protocol. RF: 300 trees, leaf 5, sqrt, seeds 42/43/44.
Preprocessing and resampling are train-only. Point metrics use mean prediction
scores, not mean per-seed metrics; boundary ties use expected counts.

## Validation results

| RF arm | AP | Hits@25 | Hits@100 | Total FP@100 | Sparse FP@100 | Sparse TP@100 |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 0.091263 | 16 | 26 | 74 | 32 | 7 |
| Positive bootstrap to 2,250 | 0.072105 | 14 | 23 | 77 | 26 | 5 |
| SMOTE to 2,250 | 0.111098 | 17 | 30 | 70 | 48 | 9 |
| Class weight 5 | 0.087994 | 15 | 22 | 78 | 21 | 5 |

SMOTE has the highest point AP and hits, but increases sparse false positives
relative to the Medium baseline. It replaces some nonsparse false positives:
total FP decreases 74 -> 70 while sparse FP increases 32 -> 48. Class weight 5
reduces sparse FP but loses four positives in Top 100. Neither finding resolves
the trade-off between sparse errors and positive retrieval. Positive bootstrap
is worse in AP and hits than the baseline.

## Within-Medium paired uncertainty

Candidate minus baseline, 500 class-stratified account draws:

| Arm | AP difference (conditional 95% interval) | Hits@100 difference (interval) | Sparse FP@100 difference (interval) |
|---|---|---|---|
| Positive bootstrap | -0.019158 [-0.031889, -0.005015] | -3 [-6, +2] | -6 [-16, -1] |
| SMOTE | +0.019835 [-0.005669, +0.047788] | +4 [-1, +11] | +16 [+3, +24] |
| Class weight 5 | -0.003269 [-0.012980, +0.006639] | -4 [-7, 0] | -11 [-20, -5] |

SMOTE AP exceeds baseline AP in each seed, but the paired AP interval crosses
zero. It is a promising point result, not established AP improvement under the
positive-lower-bound rule. Bootstrap AP decreases in every seed and its
conditional interval lies below zero. Intervals condition on frozen scores;
they exclude training/selection uncertainty and network/time dependence.
Comparisons are exploratory and not multiplicity-adjusted.

## HI-Small comparison is descriptive

| Dataset, SMOTE arm | Validation positives | AP | Hits@100 | Precision@100 | Recall@100 | Sparse FP@100 |
|---|---:|---:|---:|---:|---:|---:|
| HI-Small | 52 | 0.096537 | 12 | 12% | 23.08% | 57 |
| HI-Medium | 203 | 0.111098 | 30 | 30% | 14.78% | 48 |

Top 100 is a smaller fraction of Medium's population. At approximately the same
0.1% review fraction, Small reviews 83 accounts and finds 12/52 (precision
14.46%, recall 23.08%, sparse FP 50); Medium reviews 328 and finds 41/203
(precision 12.50%, recall 20.20%, sparse FP 110). The larger Top-100 hit count
alone does not establish generally better ranking or a solved sparse problem.

Population, typology mix and class prevalence differ. A fixed 2,250 resampling
target means about 9.1x original positives in Medium versus 50x in Small, so
class emphasis is not matched. AP differences across datasets have no paired
inference here. The old Small thresholds (57 sparse FP / 12 hits) are not Medium
success criteria. This does not isolate training size as a causal factor.

## State and next analysis

Keep the existing main model and already-used Small Test result unchanged.
Medium has more real proxy-positive examples but still has sparse ranking errors.
The next useful read-only analysis is to inspect Medium Top-100 sparse false
positives and sparse true positives, their feature values and seed stability,
before proposing further variants. A ratio-matched resampling comparison would
be a distinct, predeclared supplementary experiment. Medium human audit and the
remaining dataset-gate checks are still pending.

Fit timing contains an outlier: class-weight-5 seed 44 reports 2,622.98 seconds,
versus roughly 127–165 seconds for other fits. This is elapsed time and does not
establish a repeatable compute cost; interruptions or resource contention have
not been diagnosed. Feature extraction time is not included in those fit times.
No retraining, test evaluation or commit was performed during this review.
