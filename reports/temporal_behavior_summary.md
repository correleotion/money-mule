# Temporal/behavioral feature baseline — 2026-10-12

Implemented all 17 temporal definitions and 15 behavioral definitions in the
dictionary (17 behavioral columns after expanding holding-time quantiles).
Total: 34 additional features, built from observation-window external transfers
only, with frozen train USD rates and no hidden-label inputs.

| Split | Rows | Positives | Missing TB values before imputation | Seconds |
|---|---:|---:|---:|---:|
| train | 141,366 | 45 | 55,260 | 43.19 |
| validation | 82,412 | 52 | 11,700 | 24.78 |
| test | 82,257 | 41 | 5,988 | 27.01 |

Timing includes feature computation, loading the prior feature table, joining,
and writing the enriched CSV. It excludes initial ledger load, FX fitting and
model-input preprocessing. No model training or feature-selection result is
claimed. Definitions and thresholds are in `docs/feature_dictionary.md`.

New output tables: `data/processed/HI-Small_{train,validation,test}_all_features.csv`
(75 columns: 73 numeric features, account_id and label).
Two additional modeling sets are saved for each split:
- `transaction_temporal_behavior`: 67 inputs, supporting the E3 baseline.
- `transaction_temporal_behavior_graph`: 73 inputs, supporting initial E4a.

Six new NPZ files and two fitted preprocessing pipelines are stored under
gitignored data/processed. Median imputation + StandardScaler are fitted on
train only. Readback with `allow_pickle=False` confirms finite matrices,
unchanged IDs/labels, identical first 67 columns across new baselines, and
unchanged first 33 transaction columns relative to the original baseline.
Old transaction-only and transaction + graph outputs remain usable.

Independent train-ledger check for account 8001419A0: four external transactions
over four days give txn_per_day = 1, with mean gap 52,180 seconds. Both outflows
precede both observed inflows, so no in-window FIFO match exists: holding time
is NaN and retained_amount_share = 1. This describes the observation-only proxy,
not the account's real balance or total historical forwarding behavior.

Validation: full suite 29 passed, 1 skipped (optional full-period label CSV
unavailable), one existing visualization font warning. `git diff --check` passed.
Tests include window bounds, hidden-field independence, FX, no fund reuse,
equal-time ordering, partial allocations, split/consolidation, half-window
counterparty changes, dormancy, duplicate DataFrame indexes and preprocessing.

FIFO allocates earlier observed incoming USD to outgoing USD without reuse.
It permits partial funding; holding-time quantiles are USD-weighted. Same-time
outflows precede inflows, enforcing strict ordering. Unobserved opening funds
are ignored. This is a fungible-money proxy, not evidence of real fund provenance
or actual holding time. Matching is censored at the observation cutoff.
No-match holding times are NaN and are imputed with train-only statistics.

The 24h forwarding default, 24h dormancy + 3-event burst, and split CV ≤0.1
are documented project hypotheses, not validated business thresholds.
pass_through_ratio duplicates forwarded_within_24h by definition. Behavioral
features are flagged for E5 because their sequencing overlaps the label rule.
Entity/Bank KG relations, model training and sensitivity analysis remain pending.
