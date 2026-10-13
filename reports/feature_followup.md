# Feature and regularization follow-up — 2026-10-13

Best eligible validation configuration: **67 inputs + SMOTE + L1, C=0.01**.
Mean AP is **0.062126**, with **10 positives in Top 100 in every seed**, compared
with zero for the best 33-input configuration. This is not a held-out test result.

This round audits the inputs and compares 33 transaction, 67 transaction +
temporal/behavioral and 73 transaction + temporal/behavioral + graph inputs.
It uses the original 45 positive train accounts. Test was not loaded or scored.

## Input audit and evaluation correction

All six train/validation matrices match their CSV account IDs and labels, match
the explicit feature allowlists and contain finite values. Re-fitting median
imputation and scaling on the original train CSV reproduces the saved train and
validation matrices (rtol/atol 1e-10). Labels and IDs agree across feature sets.
This verifies joins, serialization and preprocessing; it is not independent
verification of the proxy-label truth.

The first L1 trials exposed an evaluation defect: a constant-score model could
appear to recover all 52 positives in Top 100 because label rows were sorted
positive-first. Top-K metrics now use expected hits under uniform ordering within
boundary ties. Positive-rank diagnostics show average/min/max ranks for ties.
A constant model now has Lift@K=1, regardless of input label order. The original
33-feature selected models have zero Top-100 hits and that conclusion is unchanged.

## Why inspect additional features

For the original 33-feature SMOTE/L2 model at seed 42, the first positive is rank
167 and the median positive rank is 14,986.5. Its Top-100 accounts have median
20 incoming transactions and one outgoing transaction; validation positives have
medians 8 incoming and 9.5 outgoing. This is descriptive evidence of a ranking
mismatch, not a causal explanation.

The train feature table also contains redundant information:

- `format_share_reinvestment` is constant in train.
- `pass_through_ratio` equals `forwarded_within_24h`.
- `txn_per_hour` equals `txn_per_day / 24`.

The current comparison retains these columns so feature sets stay consistent.
L1 coefficient tables document which features survive regularization; individual
coefficients should not be interpreted causally, especially with correlated inputs.

## Shared experiment design

Methods: baseline, positive bootstrap with replacement and SMOTE. Both samplers
target 2,250 positive rows, preserving all 141,321 negatives. They do not increase
the 45 real positive accounts. All methods use C=0.01/1, L1/L2 and seeds 42/43/44,
without class weights. Selection uses highest mean validation AP among settings
that converge for all three seeds. AP means average precision, not trapezoidal area.

The preliminary unbounded attempts were interrupted because some L1 fits ran for
minutes. The completed grid uses max_iter=100 and a 20-second isolated fit budget
for every model. Timed-out/nonconverged attempts are recorded and excluded; this
limits conclusions about those parameter settings and does not establish that
one regularization family is intrinsically inferior. The final model seed is 42,
fixed in advance rather than selected for its score.

## Reproduction

Run `notebooks/06_feature_followup.ipynb` with the project .venv, or:

```powershell
.venv\Scripts\python.exe -m src.models.feature_followup
```

Config: `configs/feature_followup.yml`. Local detailed outputs are under
`data/processed/feature_followup/` and are gitignored. Re-running replaces them.
Each feature folder includes per-run metrics, coefficients, Top-100 rows,
positive ranks and the selected model (expects notebook-preprocessed inputs).

Verification: full test suite **40 passed**, including tie-order invariance,
input-label mismatch rejection, both regularizers, isolated-fit readback, time
budget cleanup and an end-to-end follow-up without a test input file.

## Limits and next work

Five training-label permutations per feature set are sanity checks, not a formal
leakage guarantee. Seed standard deviation is not a confidence interval. The
temporal/behavioral group is rule-adjacent, so E5 ablation and uncertainty checks
remain necessary. Test evaluation is reserved until feature/sampling choices are
frozen. Additional train snapshots and new real positive data were not added in
this round. Proxy-label recovery does not establish real-world money-mule accuracy.

## Completed validation results

| Inputs | Best eligible method | Penalty | C | Mean AP | Seed SD | Mean hits@100 | Recall@100 |
|---:|---|---|---:|---:|---:|---:|---:|
| 33 | smote | l2 | 1 | 0.003680 | 0.000077 | 0 | 0.0000 |
| 67 | smote | l1 | 0.01 | 0.062126 | 0.003207 | 10 | 0.1923 |
| 73 | smote | l1 | 0.01 | 0.053023 | 0.002767 | 9 | 0.1731 |

Completed 108 attempts: {'ok': 74, 'timeout': 34}. All 15 label-shuffle runs completed. Saved model scores were reproduced for all three feature sets.

Best per method and all K values: `data/processed/feature_followup/comparison.md` and `all_validation_summary.csv`.

The best eligible configuration is 67 inputs + SMOTE + L1, C=0.01. Its three seeds each recover 10 of the 52 validation positives in Top 100 (Precision=10%, Recall=19.23%). L1 retains 21?23 nonzero coefficients. Seed 42 has first positive rank 1 and median positive rank 12,210. Thus the improvement is concentrated at the top; many positives remain poorly ranked.

Adding six graph columns does not improve this SMOTE/L1 setting in the current grid. This is a validation observation, not a general conclusion that graph information is unhelpful.

| Inputs | Mean shuffled AP | Min | Max |
|---:|---:|---:|---:|
| 33 | 0.000613 | 0.000492 | 0.000724 |
| 67 | 0.001534 | 0.000528 | 0.005362 |
| 73 | 0.002090 | 0.000500 | 0.006959 |

Actual-label scores exceed the five shuffled-label scores for each feature set. This supports a feature-label relationship, but five permutations do not prove leakage absence or statistical superiority.

Next prioritize E5 ablation (remove rule-adjacent behavioral inputs) and uncertainty checks before final test evaluation. More real positive observations remain valuable; the training population is still only 45 real positive accounts.
