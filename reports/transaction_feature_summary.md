# Transaction feature baseline — 2026-10-12

Executed all code cells in `notebooks/03_features.ipynb` against the local
HI-Small ledger (5,078,345 transactions), using Option-E snapshot labels.

| Snapshot | Rows | Label 1 | Label 0 | Feature columns |
|---|---:|---:|---:|---:|
| train | 141,366 | 45 | 141,321 | 33 |
| validation | 82,412 | 52 | 82,360 | 33 |
| test | 82,257 | 41 | 82,216 | 33 |

Outputs: `data/processed/HI-Small_{train,validation,test}_transaction_features.csv`
(gitignored). Each has 35 columns: account_id, label, and 33 features.
Do not pass account_id or label to the model as features.

The dictionary previously omitted Reinvestment. Seven observed payment formats
produce seven share columns, bringing the 23 feature definitions to 33 columns.
FX rates cover all 15 currencies, are fitted up to the train observation end,
and are frozen for validation/test. Aggregates use only each observation window.

Independent ledger calculation for train account `8001419A0` agrees with the
feature output: inbound 250.117178 USD, outbound 43,621.291289 USD. Self-transfers
are excluded from both aggregates and counted separately.

Validation: full pytest suite completed with 15 passed, 1 skipped;
`git diff --check` passed. Matplotlib, already declared in pyproject.toml,
was installed into the local .venv to allow the existing EDA tests to collect.

Undefined empty-group statistics remain NaN; zero-volume concentration is NaN.
Model preprocessing must handle these values. No graph features or trained-model
comparison have been implemented or evaluated in this run.
