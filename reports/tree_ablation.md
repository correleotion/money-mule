# E4a / E4b / E5 ablation and tree tuning (validation only)

`python -m src.features.kg_tables` builds the Entity/Bank KG features;
`python -m src.models.tree_ablation --stage ablation|tuning` runs the comparison
(config `configs/tree_baselines.yml`, outputs under gitignored `data/processed/tree_ablation/`).
**The test set was not touched** (it was used once, see `tree_baselines.md`). Validation: 52 positives.
Scores are averaged over seeds 42-44. Intervals are paired bootstrap (500 draws), conditional on the
frozen models; they exclude training uncertainty (45 train positives) and the fact that the arms were
chosen on this same validation set. 18 comparisons were run, so a single interval just excluding zero
is weak evidence.

## Feature sets
E2 33 · E3 67 · E4a 73 (+6 Account graph) · **E4b 81 (+8 Entity/Bank KG)**. E5 variants drop the
behavioral columns plus inbound/outbound counts: E3_E5 48, E4a_E5 54, E4b_E5 62.

E4b features (`src/features/kg.py`, observation window only; ownership used only for accounts already
observed in the window, since OWNS/HELD_AT have no timestamps): `entity_active_account_count`,
`entity_bank_count`, `entity_external_counterparty_count`, `same_entity_counterparty_share`,
`cross_bank_counterparty_share`, `counterparty_bank_count`, `counterparty_entity_count`,
`bank_active_account_count`. Ledger bank IDs are zero-padded and the accounts file is not; keys are
matched with leading zeros stripped (100% of 515,088 ledger accounts matched). No branch/device/address data exists.

## Validation AP / Hits@100 (mean score over 3 seeds)

| Arm | E2 33 | E3 67 | E4a 73 | E4b 81 | E3_E5 48 | E4a_E5 54 | E4b_E5 62 |
|---|---|---|---|---|---|---|---|
| RF + SMOTE 2,250 | .121 / 8 | .097 / 12 | .121 / 12 | .123 / 12 | .129 / 13 | .187 / 13 | .187 / 13 |
| RF class weight 5 | .092 / 8 | .098 / 12 | .160 / 12 | .170 / 12 | .129 / 12 | .193 / 12 | .193 / 12 |
| LightGBM weight 50 | .126 / 9 | .082 / 11 | .102 / 13 | .111 / 12 | .106 / 11 | .168 / 12 | .165 / 12 |

## Paired differences (AP, 95% interval; hits@100 almost always includes 0)
- **E4a vs E3** (Account graph): positive in all three arms (RF SMOTE +0.024 [+0.001, +0.060], RF weight 5
  +0.063 [+0.014, +0.103], LightGBM +0.020 [-0.020, +0.063]); with E5 columns removed it is clearer
  (+0.059 [+0.007, +0.096], +0.065 [+0.012, +0.100], +0.063 [+0.018, +0.112]).
- **E4b vs E4a** (extra Entity/Bank relations): about zero everywhere (RF SMOTE +0.001 [-0.012, +0.016],
  RF weight 5 +0.010 [-0.003, +0.025], LightGBM +0.009 [-0.026, +0.042]; with E5 -0.001, 0.000, -0.003).
  **No incremental value of the typed Entity/Bank KG features is shown on validation.**
- Hits@100 is stuck at 12-13 of 52 for every graph set; gains show up in AP (positives ranked
  higher), not in how many reach the top 100.
- E5 variants score at least as well as the full sets (E3_E5 AP 0.129 vs E3 0.097 for RF SMOTE), so the
  behavioral columns that overlap the label rules are not what drives validation performance here.
  This agrees with the earlier LR result and is not shown superior without intervals.

## Hyperparameter tuning (E3, validation, AP mean of 3 seeds)
RF grid (min_samples_leaf 1/5/20 x max_features sqrt/0.3): the existing default (5, sqrt; AP 0.097) is the
best. LightGBM grid (num_leaves 7/15/31 x min_child_samples 20/100 x n_estimators 100/200/400): best is
7 / 20 / 100 (AP 0.105) versus default 15 / 20 / 200 (0.082); difference +0.023 [-0.028, +0.085], hits@100
-1 [-4, +2], not distinguishable. Larger trees do worse. The grid is small and was not applied to the test
evaluation, whose arms were frozen earlier.

## Not done
No test re-scoring (it would turn the test set into a selection set). Second train snapshot not added
for the same reason; if it is added, rerun everything and treat test as used. Label-shuffle checks and E6
alternative proxy label for trees remain pending.
