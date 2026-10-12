# Account graph features — 2026-10-12

Executed notebook 03 against local HI-Small using NetworkX 3.6.1. Six topology
features join the 33 transaction features. Each output has 41 columns including
account_id and label; only the 39 numeric features are model inputs.

| Snapshot | Nodes | Directed edges | Labeled rows | Positives | Seconds |
|---|---:|---:|---:|---:|---:|
| train | 511,548 | 534,149 | 141,366 | 45 | 11.16 |
| validation | 253,004 | 302,531 | 82,412 | 52 | 6.29 |
| test | 253,113 | 302,710 | 82,257 | 41 | 7.34 |

Timing includes graph construction, feature computation, join and CSV writing;
excludes ledger loading, FX fitting, label construction and transaction features.
These are one-run timings, not comparisons against other libraries. Process-wide
cumulative peak RSS was 2.367 GiB on macOS, including the ledger and existing
transaction tables, not graph-only RAM. Graphs are released between snapshots.

Outputs (gitignored):
- `data/processed/HI-Small_train_transaction_graph_features.csv`
- `data/processed/HI-Small_validation_transaction_graph_features.csv`
- `data/processed/HI-Small_test_transaction_graph_features.csv`
- `data/processed/HI-Small_graph_run.json` (timing and graph counts)

Independent train-ledger check for account `8001419A0`: 2 incoming counterparties,
1 outgoing, 3 unique in total, reciprocal share 0; all match the generated table.
Graph keys include bank IDs; self-only accounts remain isolated and unlabeled
neighbors remain in the graph. Window bounds are inclusive. Duplicate transfers
are aggregated; sender-paid and receiver-received USD volumes are stored
separately using frozen train rates. Labels and temporal config are unchanged.

Validation: full suite 18 passed, 1 skipped (optional processed full-period label
CSV unavailable); `git diff --check` passed. Tests cover boundaries, future and
hidden-field exclusion, duplicate transfers, FX, cross-bank account collisions,
self-only nodes, components, reciprocity, joins and invalid amounts.

No model comparison, Entity/Bank relations, centrality, community algorithms or
GNN were run. Predictive benefit remains unmeasured. Fan imbalance and degree
counts may overlap activity features; preserve ablation/circularity checks.
