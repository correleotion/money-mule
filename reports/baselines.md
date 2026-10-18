# E0 / E1 baselines on validation — 2026-10-16

No model was fitted. Only the validation table (82,412 accounts, 52 positives)
was read; test was not loaded. Reproduce with
`.venv\Scripts\python.exe -m src.evaluation.baselines`
(code: `src/evaluation/baselines.py`, tests: `tests/test_baselines.py`,
output: gitignored `data/processed/baselines_validation.csv`).

## Rules fixed before looking at results

- **E0:** uniformly random scores, 1,000 draws (seed 0), mean of metrics.
- **E1 (primary):** rank by `unique_all_counterparties`, higher = review first.
  Chosen because it is not derived from the label definition and is easy to
  explain. Direction and feature were not tuned on validation.
- **Reference only:** `forwarded_within_24h`, flagged rule-adjacent to the label
  definition (CLAUDE.md open decision); not an E1 candidate.
- Ties use the same expected-hits convention as the models
  (`src/evaluation/metrics.py`).

## Results (validation, 52 positives, prevalence 0.063%)

| Ranking | AP | Hits@25 | Hits@50 | Hits@100 | Recall@100 | Lift@100 |
|---|---:|---:|---:|---:|---:|---:|
| E0 random | 0.00073 | 0.01 | 0.02 | 0.05 | 0.10% | 0.84 |
| **E1 unique_all_counterparties** | **0.00180** | 0 | 0 | 0 | 0% | 0 |
| Reference forwarded_within_24h | 0.00069 | 0.02 | 0.05 | 0.11 | 0.21% | 1.76 |
| Best LR so far (E5 48 inputs, SMOTE, L1) | 0.0889 | 6.33 | – | 11 | 21.2% | – |
| LR 67 inputs (SMOTE, L1) | 0.0621 | 4.33 | – | 10 | 19.2% | – |

LR rows are the three-seed means already in `reports/robustness.md` and
`reports/feature_followup.md`; `–` means not recomputed here.

## What this shows

- The best LR is roughly 50x the E1 AP and 120x the E0 AP, and recovers 11 of 52
  positives in the top 100 where both E1 and E0 recover none (E0 expects 0.05).
  The gap is far larger than the seed spread (SD 0.014) and bootstrap intervals
  reported before, so the models add value over these simple rankings.
- E1 has AP above random (0.0018 vs 0.0007) but zero top-100 hits. Positives have
  a slightly higher counterparty count than negatives (median 4 vs 3; percentile
  0.75 vs 0.52), but the very highest-count accounts (top 100) are hubs that are not
  positives. The rule helps a little across the whole ranking and not at the top,
  which is where limited investigation capacity operates.
- The rule-adjacent reference is close to random (AP 0.00069): this single feature
  does not rank the validation positives. That is mild evidence against simple
  label circularity through `forwarded_within_24h` alone; combinations of
  behavioral features can still be rule-adjacent, so E5 remains necessary.

## Limits

- Validation has only 52 positives. A one-account change moves Hits@100 by 1, and
  E1/E0 AP values are tiny and imprecise; no confidence interval was computed here.
- E0 AP is slightly above prevalence (0.00073 vs 0.00063) because AP is not
  unbiased for random rankings when positives are rare; use Lift/Hits for comparison.
- Only one E1 rule was pre-registered. Other rules (e.g. `abs_total_flow`) were not
  run, to avoid selecting a rule from results.
- Results do not establish money-mule detection accuracy; labels are proxy labels
  on synthetic data.
