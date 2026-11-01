# Ranking-objective experiment (design, fixed before any result)

2026-10-30, branch exp/neighbor-features. Validation only; Small test not loaded.
Question: does optimizing a ranking objective directly (top-heavy) reduce sparse FP at
K=100 compared with the classification objective? Saved train-fitted E3 inputs (67).

Arms (seeds 42/43/44):
- `rf_ref`: RF 300/leaf5/sqrt + SMOTE 2,250 (the reference; reproduces AP 0.0973).
- `lgbm_binary`: LightGBM binary, class weight 50 (best earlier LightGBM weight),
  no SMOTE. Control that separates model family from objective.
- `lgbm_rank`: LightGBM lambdarank, no SMOTE, 15 groups, positives and negatives
  split at random (per seed) into equal groups so every group has positives,
  lambdarank_truncation_level 100.
Shared LightGBM params, fixed now: n_estimators 300, learning_rate 0.05,
num_leaves 15, min_child_samples 20, subsample 0.8 (freq 1), colsample_bytree 0.8.
No tuning after seeing results.

Criteria vs `rf_ref`: sparse FP@100 below reference AND hits@100 >= 12 AND AP better in
every seed with paired 500-draw bootstrap interval entirely above zero. Also report AP,
hits@25/50/100, total FP, sparse TP/FP. `lgbm_rank` vs `lgbm_binary` read as the
objective effect. Lower sparse FP with the same hits is a composition shift only.
Limits: validation reused; 3 sparse positives; 45 train positives; exploratory.
