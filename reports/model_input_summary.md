# Model inputs — 2026-10-12

`src/models/preprocessing.py` and notebook 03 step 8 prepare two baselines:
transaction-only (33 columns) and transaction + graph (39 columns).
Feature selection uses an explicit allowlist; IDs, label and hidden laundering
fields cannot enter X. Account IDs and binary y are retained separately.

| Split | Rows | Positive labels | Transaction X | Transaction + graph X |
|---|---:|---:|---|---|
| train | 141,366 | 45 | 141366 × 33 | 141366 × 39 |
| validation | 82,412 | 52 | 82412 × 33 | 82412 × 39 |
| test | 82,257 | 41 | 82257 × 33 | 82257 × 39 |

Pipeline: median imputation followed by StandardScaler. Both steps are fitted
only on train, with transform only on validation/test. Train-all-missing columns
are retained and filled with zero. Infinite values, invalid labels, duplicate
or missing account IDs are rejected. Feature order is identical across splits.

Actual labeled input tables currently have **zero missing feature values** in
all splits; imputation is a safeguard, not a correction of observed missing
values. Tests demonstrate that missing validation values use train medians and
that validation/test values never affect fitted preprocessing.

Artifacts (gitignored, under `data/processed/`):
- Six `HI-Small_{split}_{transaction|transaction_graph}_model_inputs.npz` files,
  each containing X, y, account_ids, feature_names. Read with
  `numpy.load(path, allow_pickle=False)`.
- Two `HI-Small_{transaction|transaction_graph}_preprocessing.pkl` files.
  These are trusted local sklearn pipelines; reuse without refitting for
  inference. Do not load pickle from untrusted sources.

All six files were read back successfully with pickle disabled. X is finite;
IDs/y match across feature sets, and the 33 transaction columns match exactly
between the two baselines. Labels remain 45/52/41 positives.
Full suite: 22 passed, 1 skipped (optional full-period label CSV unavailable),
one visualization font warning unrelated to preprocessing. No model was trained.
