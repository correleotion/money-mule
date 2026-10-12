# Money Mule Intelligence

Risk-based detection and investigation prioritization of potential
money-mule / intermediary accounts in transaction networks.

- **Concept overview**: [`CONCEPT.md`](CONCEPT.md)
- **Execution plan** (dataset gate, ablation matrix, metrics, deliverables,
  week-by-week): [`PLAN.md`](PLAN.md)
- **Agent/contributor context**: [`CLAUDE.md`](CLAUDE.md)

## Status

Week 1 validation and the 40-attempt HI-Small human audit are complete. Week
2 proxy-label construction is in progress.

| Area | Status |
|------|--------|
| Repo scaffold (`configs/`, `docs/`, `src/`, `app/`, `tests/`, `reports/`) | Done |
| Dataset acquired (IBM AMLworld HI-Small, LI-Small) | Done — see `docs/data_catalog.yml` |
| `docs/data_catalog.yml`, `docs/data_dictionary.md` | Filled in from the real downloaded files |
| `docs/labeling_protocol.md` | Option B primary rule and negative/unknown eligibility finalized |
| `docs/feature_dictionary.md` | Feature names listed, definitions/columns still TODO |
| **Week 1 dataset validation gate** (`reports/dataset_gate.md`) | **PASS** — HI-Small 10/10 complete; LI-Small automated items 1-9 pass |
| `src/data/parse_patterns.py`, `src/data/validate.py` | Implemented and tested (`tests/test_data_validation.py`) |
| `src/labels/build_proxy.py` | Option B implemented and tested on HI-Small; 735 proxy-positive accounts |
| Week 2 EDA | Reproducible tables/plots generated; 40-attempt HI-Small human review signed off (40 agreements, 0 disagreements, 0 corrections) |
| Transaction features | Implemented: 33 columns, train-only USD rates, snapshot label joins; notebook 03 writes snapshot CSVs |
| Account graph features | NetworkX snapshot graphs; six topology features joined to transaction tables via notebook 03 |
| Temporal/behavioral features | 34 columns; observation-only timing and FIFO proxy, notebook 03 steps 9–10 |
| Model inputs | Train-only imputation/scaling; 33/39/67/73-column X, separate labels and account IDs; notebook 03 |
| Visualization | One-hop account graph PNG via notebook 03 step 7 |
| Model training, evaluation modules | Stubs only (docstring + TODO), no implementation |
| Dataset Medium/Large variants (31M-180M rows) | Not downloaded; available on demand |

## Repository layout

```
configs/      dataset / feature / experiment configuration
data/         raw / interim / processed data (raw/interim/processed contents gitignored)
docs/         data dictionary, feature dictionary, labeling protocol,
              leakage controls, model card
notebooks/    EDA, data-gate, error-analysis notebooks
src/          data, labels, features, models, evaluation, visualization
app/          Streamlit investigation dashboard
tests/        leakage / split / label tests
reports/      dataset gate, EDA memo, experiment results, final report
slides/       final presentation
```

## Dataset

Primary dataset: **IBM AMLworld** (NeurIPS 2023 Datasets & Benchmarks,
arXiv:2306.16424), downloaded from Kaggle
(`ealtman2019/ibm-transactions-for-anti-money-laundering-aml`, the
IBM-recommended mirror per the `IBM/AML-Data` GitHub repo), license
CDLA-Sharing-1.0.

`data/raw/` currently holds the **HI-Small** and **LI-Small** variants
(~1.16 GB total): `*_Trans.csv` (transaction ledger), `*_accounts.csv`
(account/entity metadata), `*_Patterns.txt` (ground-truth laundering
subgraphs labeled by typology). Raw files are gitignored — see
`docs/data_catalog.yml` for source, license, and checksums, and
`docs/data_dictionary.md` for the confirmed schema.

See `docs/dataset_landscape.md` for every other AML dataset considered
during planning (Tide, AMLGentex, TransXion, SAML-D, AMLNet, Elliptic2),
with verified sources and why each was or wasn't selected.

## Quickstart

```bash
python3 -m venv .venv
.venv/bin/pip install -e .
```

Dataset re-download (requires a Kaggle account + `~/.kaggle/kaggle.json`):

```bash
.venv/bin/kaggle datasets download -d ealtman2019/ibm-transactions-for-anti-money-laundering-aml \
  -f HI-Small_Trans.csv -p data/raw
```

Next step: run proxy-label construction on HI-Small, review its prevalence and
typology breakdown, and complete the Week 2 EDA artifacts.
