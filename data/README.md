# data/

- `raw/` — immutable dataset snapshots as downloaded. Never edit in place.
  Metadata for each snapshot goes in `docs/data_catalog.yml`.
- `interim/` — intermediate cleaned/joined data, reproducible from `raw/`
  via `src/data/preprocess.py`.
- `processed/` — final feature tables (e.g. `account_features.parquet`)
  and label tables ready for modeling.

None of this directory's data files are committed to git (see
`.gitignore`); only this README and folder placeholders are tracked.
