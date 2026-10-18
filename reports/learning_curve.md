# Learning curve over real train positives — 2026-10-16

Question: does validation ranking still improve as the model sees more of the
45 real train positives? This is a cheap hint of whether adding real positives
(the second train snapshot) is likely to help. Validation only; test not loaded.

Reproduce: `.venv\Scripts\python.exe -m src.models.learning_curve`
(config `configs/learning_curve.yml`, code `src/models/learning_curve.py`, tests
`tests/test_learning_curve.py`; outputs in gitignored `data/processed/learning_curve/`).

## Setup

- Fixed setting = current best LR (`reports/robustness.md`): E5 48 inputs, L1,
  C=0.01, SMOTE to 2,250 positive rows, max_iter 1,000, 120-second fit budget.
- All 141,321 train negatives are always kept. Levels: 15, 25 and 35 positives
  (10 random subsets each, drawn without replacement) and all 45 (seeds 42/43/44).
- Preprocessing was fit once on the full train table and was not refit per subset.
- 33 of 33 fits converged.

## Results (validation, 52 positives)

| Train positives | Runs | Mean AP | AP SD | AP min-max | Mean hits@25 | Mean hits@100 | Hits@100 min-max |
|---:|---:|---:|---:|---|---:|---:|---|
| 15 | 10 | 0.0392 | 0.0318 | 0.0023-0.0855 | 3.5 | 5.9 | 0-9 |
| 25 | 10 | 0.0564 | 0.0375 | 0.0178-0.1193 | 4.6 | 8.5 | 7-10 |
| 35 | 10 | 0.0684 | 0.0272 | 0.0374-0.1166 | 5.3 | 9.8 | 9-11 |
| 45 | 3 | 0.0889 | 0.0141 | 0.0733-0.1006 | 6.3 | 11.0 | 11-11 |

The 45-positive level reproduces the earlier result (mean AP 0.088936, 11 hits in
every seed), which checks that this module uses the same pipeline.

## Reading

**Pre-registered rule (fixed in the config before running): "flat".** Mean AP at 45
exceeds mean AP at 25 by 0.0325, which is not larger than the subset SD at 25
(0.0375). This is the formal result and must be reported as such.

**The rule was poorly designed.** It compares a difference of means with the SD of
single runs, which is much larger than the uncertainty of a mean; with this much
subset-to-subset variation it could almost never return "still rising". This is
recorded as a design error, not used to overturn the result.

**Descriptive pattern (post hoc, supporting evidence only).** Mean AP and mean
hits@100 rise at every step (AP 0.039 -> 0.056 -> 0.068 -> 0.089; hits@100
5.9 -> 8.5 -> 9.8 -> 11), the spread narrows, and the curve shows no sign of
levelling off at 45. This supports, but does not prove, that more real positives
would help.

**Decision taken with the user:** the second train snapshot (45 -> ~85 positive
rows) is worth doing and is the main next step, not optional. Changing the dataset
(LI or Medium) is not needed now.

## Limits

- All subsets come from the same 45 positives, so levels are not independent and
  the curve cannot say how a different set of positives (e.g. from Sep 7) behaves.
- The curve stops at 45; it does not predict the size of the gain at ~85.
- Validation has 52 positives; a single account moves hits@100 by 1.
- Run-to-run variation is driven mainly by which positives are drawn.
- A first run had a bookkeeping bug: the level column was overwritten by
  `ranking_metrics`' validation-positive count (52), so the automatic summary was
  wrong while per-run metrics were fine. Fixed (column renamed `train_positives`)
  and rerun with the same seeds; per-run values were identical.
