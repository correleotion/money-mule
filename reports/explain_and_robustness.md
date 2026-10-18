# Label robustness (E6), label-shuffle, error analysis and SHAP (validation only)

Code: `src/models/e6_label_robustness.py`, `src/models/explain_and_errors.py`
(config `configs/tree_baselines.yml`; outputs under gitignored `data/processed/e6/` and
`data/processed/explain/`). The test set was not touched. Final model (frozen before the test run):
**E3 Random Forest + SMOTE 2,250**.

## E6: pre-registered Option A positives
Option A (inbound strictly before outbound within the same attempt, all 8 typologies, including
RANDOM and BIPARTITE) replaces Option B's positive rule; negatives and observability are unchanged.
Code: `qualifying_events(..., rule="A")` / `build_all_snapshot_labels(..., positive_rule="A")`.

| Split | Option A positives | Option B positives | Shared | A only | B only |
|---|---:|---:|---:|---:|---:|
| Train | 49 | 45 | 44 | 5 | 1 |
| Validation | 52 | 52 | 51 | 1 | 1 |
| Test | 39 | 41 | 37 | 2 | 4 |

The two definitions produce almost the same positives on HI-Small, so E6 is a weak stress test of the
label definition; do not read it as evidence of robustness to materially different definitions.
Option A is not a superset of B (B credits FAN-IN/OUT endpoints through cross-attempt outflows).

Model (RF + SMOTE 2,250, 3 seeds averaged), scored on Option-A validation labels (AP / hits@100):

| Feature set | Trained on Option A | Trained on Option B |
|---|---|---|
| E4b (81 inputs) | 0.106 / 11 | 0.107 / 11 |
| E4b_E5 (62 inputs) | 0.158 / 12 | 0.171 / 12 |

Trained-A minus trained-B AP: -0.001 [-0.015, +0.013] (E4b) and -0.012 [-0.037, +0.008] (E4b_E5), so no
detectable difference. Trained-A minus rule B: +0.104 [+0.033, +0.237] (E4b), hits@100 +11 [5, 17].

## Label-shuffle diagnostic
Train labels permuted (same class counts), RF + SMOTE 2,250, validation:

| Feature set | Actual labels AP / hits@100 | 5 shuffled fits AP / hits@100 |
|---|---|---|
| E3 | 0.091 / 12 | 0.0006-0.0013 / 0-1 |
| E4b | 0.123 / 11 | 0.0007-0.0018 / 0-2 |

Shuffled-label models sit at the random floor (prevalence 0.063%), so the signal depends on the labels
rather than a pipeline artifact. This is a diagnostic, not proof of no leakage.

## Error analysis (E3 RF, validation, Top-100 budget)
12 of 52 positives are inside the top 100 and 40 are outside (median rank about 18,600 of 82,412).
Qualifying typologies (an account can appear in several):

| Typology | Captured | Missed | Total |
|---|---:|---:|---:|
| STACK | 3 | 22 | 25 |
| CYCLE | 2 | 13 | 15 |
| SCATTER-GATHER | 3 | 5 | 8 |
| GATHER-SCATTER | 4 | 0 | 4 |
| FAN-OUT | 2 | 0 | 2 |
| FAN-IN | 1 | 0 | 1 |

Median features, captured vs missed: inbound transactions 15.5 vs 8; outbound 7.5 vs 12; abs total flow
131k vs 63k USD; unique counterparties 3.5 vs 4; share forwarded within 24h 0.11 vs 0.50. Missed accounts
(mostly STACK and CYCLE) are smaller and forward a larger share quickly, but the model ranks them low,
so it is not keying on forwarding speed. Counts are small (52 positives); treat as hypotheses.

## SHAP (TreeExplainer, E3 RF seed 42, 52 positives + top-100 + 3,000 random negatives)
Mean absolute SHAP, all sampled accounts: `recent_vs_earlier_window_change` 0.055 (about 6 times the
next feature), `recency_inbound` 0.010, `weekend_share` 0.008, `format_share_ach` 0.006,
`new_counterparty_rate` 0.006. Positives are pushed up mainly by `recent_vs_earlier_window_change`
(+0.061 mean) and `format_share_ach`. The top-ranked accounts (including false positives) share an
unusually high ACH share (z about 4.5) and a recent activity jump. Per-account top reasons:
`data/processed/explain/shap_top_cases.csv`.

Caveats: SHAP describes the model, not causal drivers. The top feature is a behavioral/temporal column
that the dictionary flags as label-adjacent (E5), though E5 variants score at least as well on
validation (`tree_ablation.md`). SHAP uses one seed, while the alert queue uses the 3-seed average.
