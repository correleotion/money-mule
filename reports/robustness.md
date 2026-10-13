# E5, redundant inputs and uncertainty — 2026-10-14

Removing the 19 flagged rule-adjacent inputs improves observed validation AP:
**0.062126 → 0.088936** with SMOTE + L1, and Top-100 positive hits increase from
**10 to 11 in every seed**. The simplified 46-input E5 variant is essentially
unchanged at AP 0.088880. However, paired bootstrap AP differences include zero:
these results do not establish statistical superiority. Test remains untouched.

## Controlled comparison

All variants use the same original train/validation population (45/52 positive
accounts), original-train-fitted preprocessing, L1, C=0.01, seeds 42/43/44 and
no class weights. Bootstrap sampling with replacement and SMOTE both target
2,250 positive train rows. This is a fixed-setting feature ablation, not a new
hyperparameter search or a tuned comparison of the baseline model family.

| Variant | Inputs | Removed | Mean SMOTE AP | Seed SD | Mean hits@25 | Hits@100, each seed |
|---|---:|---|---:|---:|---:|---:|
| Original | 67 | None | 0.062126 | 0.003207 | 4.33 | 10 |
| Cleaned | 64 | Constant and redundant columns | 0.060239 | 0.003173 | 4.00 | 10 |
| Initial E5 | 48 | 17 behavioral + inbound/outbound transaction counts | 0.088936 | 0.014074 | 6.33 | 11 |
| Initial E5, cleaned | 46 | E5 plus constant and redundant time column | 0.088880 | 0.014006 | 6.00 | 11 |

The cleaning removes `format_share_reinvestment` (constant in train),
`pass_through_ratio` (alias of `forwarded_within_24h`) and `txn_per_hour`
(linear duplicate of `txn_per_day`). The behavioral alias is already absent
in E5, so its cleaning removes only two additional inputs. Choices are checked
on train, not selected by validation correlations.

The E5 removal follows the feature dictionary's flagged 17 behavioral columns
and two transaction counts. This is an initial ablation of the current 67-input
candidate, not the full future Entity/Bank KG E4b/E5 experiment. Correlated
information can remain in retained inputs; E5 is not proof of no circularity.

All 36 ablation fits converged within max_iter=1,000 / 60-second fit budget.
The fixed baseline (L1, C=0.01, no sampling) has zero active coefficients and
AP equal to prevalence; it is not the previously tuned L2 baseline. Top-K
scores for tied outputs are expected hits, not positive-first row counts.

## Conditional validation-account uncertainty

500 paired, class-stratified account bootstraps use the frozen seed-42 SMOTE
models and the same account draws for every variant. Positive/negative counts
stay at 52/82,360. This bootstrap estimates score uncertainty, not training
oversampling. It does not refit models, account for selection on validation,
estimate prevalence uncertainty or model graph/time dependence between accounts.

These intervals refer to the **single seed-42 score**, not the three-seed mean:

| Variant | Seed-42 AP | Conditional 95% AP interval | Precision@100 interval | Recall@100 interval |
|---|---:|---|---|---|
| Original | 0.064596 | 0.017765–0.143259 | 5%–15% | 9.62%–28.85% |
| E5 | 0.100615 | 0.029370–0.187707 | 5%–17% | 9.62%–32.69% |
| E5, cleaned | 0.100448 | 0.029356–0.187239 | 5%–17% | 9.62%–32.69% |

Paired AP change, E5 minus original: **+0.036019**, conditional 95% interval
**−0.013949 to +0.095057**. The interval crosses zero. More independent
observations are needed before a confident generalization claim.

## Missed positives

The seed-42 E5 model misses 41 of the 52 positives at K=100. Qualification
typologies are joined only after prediction from the validation label horizon
(2022-09-08), with self-transfers excluded, and are never model inputs.

| Typology | Captured | Missed | Total membership |
|---|---:|---:|---:|
| STACK | 3 | 22 | 25 |
| CYCLE | 2 | 13 | 15 |
| SCATTER-GATHER | 3 | 5 | 8 |
| GATHER-SCATTER | 4 | 0 | 4 |
| FAN-OUT | 1 | 1 | 2 |
| FAN-IN | 1 | 0 | 1 |

Accounts may qualify in multiple typologies; these rows must not be summed as
unique-account totals. Small per-typology samples are descriptive, not reliable
estimates of performance on each laundering pattern. STACK and CYCLE remain
the main observed gaps.

## Targeted longer-budget retries

Two high-C settings with earlier partial successes were retried, using three
seeds and the same max_iter=1,000 / 60-second budget. All six converged:

| Setting | Mean AP | Mean hits@100 |
|---|---:|---:|
| 67 inputs, baseline L1, C=1 | 0.023474 | 8 |
| 73 inputs, SMOTE L2, C=1 | 0.027814 | 6 |

This resolves those settings' budget failures, not all 34 previous timeouts.
Neither changes the leading observed candidate in this round.

## Reproduce and continue

Run `notebooks/07_robustness.ipynb`, or:

```powershell
.venv\Scripts\python.exe -m src.models.robustness
```

Settings: `configs/robustness.yml`. Models, scores, exact retained-column lists,
all 36 runs, bootstrap draws/intervals, paired differences, typology details and
retry results are under gitignored `data/processed/robustness/`. Re-running
replaces these local outputs. Models expect the retained columns of the
notebook's preprocessed matrices; do not send raw transactions directly.

Verification: full suite 44 passed; four focused robustness tests passed again
after the final analysis changes. All 12 saved models reproduce their saved
validation scores, all variants have the same IDs/labels, all 500 bootstrap
replicates per variant preserve class counts, and all six retries succeeded.

Keep both E5 variants as candidates. The 46-input variant removes redundant
information with nearly identical observed performance, while the 48-input
variant is slightly better at K=25. More real positive observations and temporal
robustness checks are the next priority. Train still has only 45 real positive
accounts; neither SMOTE nor either bootstrap creates new independent evidence.
No label-rule change, additional train snapshot or final test evaluation was
performed in this round.
