# SMOTE vs class weight and oversampling level — 2026-10-14

Answers three advisor questions (2026-10-14): is ~2,000 added positive rows
enough, does adding more distort the model, and should imbalance be handled
with SMOTE or class weights. Validation only; test was not loaded or scored.
Labels are Option-E proxies, not confirmed money-mule outcomes.

## Design

- Inputs: original 67 transaction + temporal/behavioral columns and initial E5
  (48 columns; removes 17 behavioral columns plus inbound/outbound counts).
  Notebook 03 outputs were regenerated locally; rows/positives unchanged
  (train 141,366 / 45, validation 82,412 / 52).
- Model: Logistic Regression, L1, C=0.01 (the leading setting from
  `reports/robustness.md`), max_iter=1,000, 180-second fit budget.
- Methods: baseline (no balancing), class weight, positive bootstrap
  (RandomOverSampler) and SMOTE (k=5). All 141,321 train negatives are kept.
- Matched levels: 2,250 / 7,066 / 14,132 / 35,330 / 70,661 / 141,321 positive
  rows (the last is 1:1). Class weight gives the 45 real positives weight =
  level / 45 (50 to 3,140), so each method reaches the same positive:negative
  balance. No method adds real positive accounts.
- Seeds 42/43/44. 114 fits, all converged within budget.
- Distortion checks: mean validation score, median validation-positive rank,
  coefficient Spearman correlation and top-10 |coefficient| overlap against the
  same method's 2,250 level (same seed), and SMOTE rows breaking integer/binary
  constraints observed in real train values (after inverting train scaling).
- sklearn 1.9.0, imbalanced-learn 0.14.2. SMOTE at 2,250 on 67 inputs reproduced
  the earlier mean AP 0.062126 from `reports/feature_followup.md`.

## 1. SMOTE vs class weight (best level, 2,250)

Mean over three seeds; 52 validation positives.

| Inputs | Method | Mean AP | Seed SD | Hits@25 | Hits@100 |
|---:|---|---:|---:|---:|---:|
| 67 | SMOTE | 0.0621 | 0.0032 | 4.3 | 10.0 |
| 67 | Class weight | 0.0502 | 0.0000 | 3.0 | 9.0 |
| 67 | Bootstrap | 0.0457 | 0.0094 | 3.3 | 9.3 |
| 48 | SMOTE | 0.0889 | 0.0141 | 6.3 | 11.0 |
| 48 | Class weight | 0.0459 | 0.0000 | 5.0 | 10.0 |
| 48 | Bootstrap | 0.0448 | 0.0060 | 4.7 | 9.3 |

SMOTE has the highest AP, but its Top-100 advantage is one account. No
confidence interval was computed here, and earlier paired intervals on this
validation set were wide (`reports/robustness.md`), so superiority is not
established. Class weight is deterministic across seeds and adds no rows.

Baseline at C=0.01 sets every coefficient to zero (constant scores; AP 0.0006
= prevalence). This reflects strong L1 regularization without balancing, not
an upper limit for unbalanced models; baseline L1 at C=1 earlier reached AP
0.023 with 8 hits@100.

## 2. Does adding more positive rows help? No

Mean AP by level (hits@100 in parentheses):

| Inputs | Method | 2,250 | 7,066 | 14,132 | 35,330 | 70,661 | 141,321 (1:1) |
|---:|---|---:|---:|---:|---:|---:|---:|
| 67 | SMOTE | 0.062 (10) | 0.039 (8) | 0.027 (7) | 0.024 (4.3) | 0.022 (4) | 0.017 (4) |
| 67 | Class weight | 0.050 (9) | 0.024 (7) | 0.022 (5) | 0.019 (4) | 0.016 (4) | 0.013 (4) |
| 67 | Bootstrap | 0.046 (9.3) | 0.024 (7) | 0.023 (5) | 0.019 (4) | 0.017 (4) | 0.013 (4) |
| 48 | SMOTE | 0.089 (11) | 0.064 (9) | 0.041 (9.7) | 0.030 (7.3) | 0.024 (7) | 0.021 (6.3) |
| 48 | Class weight | 0.046 (10) | 0.026 (8) | 0.018 (6) | 0.015 (4) | 0.016 (4) | 0.017 (6) |
| 48 | Bootstrap | 0.045 (9.3) | 0.027 (8) | 0.019 (6.3) | 0.015 (4.3) | 0.016 (5) | 0.017 (6) |

Every method and input set is best at the smallest tested level. Levels below
2,250 were not tested in this run, so the optimum may be lower.

## 3. Does it distort the model? Yes

| Check (67 inputs) | 2,250 | 141,321 (1:1) |
|---|---:|---:|
| Mean validation score, SMOTE / class weight | 0.023 / 0.023 | 0.296 / 0.316 |
| Coefficient Spearman vs 2,250, SMOTE / class weight | 1 / 1 | 0.63 / 0.67 |
| Top-10 feature overlap vs 2,250, SMOTE / class weight | 100% / 100% | 37% / 30% |
| Nonzero coefficients, SMOTE / class weight | 22.3 / 26 | 48.7 / 47 |

- Scores inflate about 13-fold while true validation prevalence is 0.06%;
  predicted probabilities are not calibrated risk.
- The features the model relies on change substantially as the level rises
  (E5 shows the same pattern: Spearman 0.60–0.64, overlap 30–33% at 1:1).
- SMOTE synthetic rows violate real-data constraints at every level: 100% have
  a fractional value in a whole-number column (e.g. transaction counts). On
  67 inputs, 37% also have a fractional binary indicator; E5 retains one
  binary column with no fractional values.

## Decision for the next models

For Random Forest and LightGBM, use class weight as the primary imbalance
method, tuned on validation over low weights (1 / 5 / 10 / 50), with SMOTE at
2,250 kept as one comparison arm. Reasons: SMOTE's advantage is small and
unconfirmed, its synthetic rows are impossible values that tree split points
may exploit, and class weight is deterministic and natively supported. These
LR results do not automatically transfer to tree models, so the level must be
re-selected per model on validation.

## Limits

- One model family, one penalty and one C value; levels below 2,250 untested.
- Seed SD is not a confidence interval; no paired bootstrap was run here.
- 45 real train positives; no level of oversampling or weighting adds
  information beyond those accounts.
- Constraint checks use integer/binary columns inferred from real train
  values; imputed columns with non-integer medians are not flagged.

## Reproduce

```powershell
.venv\Scripts\python.exe -m src.models.balance_comparison
```

Config: `configs/balance_comparison.yml`. Outputs (gitignored) under
`data/processed/balance_comparison/`: `balance_runs.csv`, `balance_summary.csv`,
`coefficients.csv`, `coefficient_drift.csv`, `smote_constraint_violations.csv`,
`metadata.json`. Requires notebook 03 outputs. Full test suite: 47 passed.
