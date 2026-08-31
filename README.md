# Money Mule Intelligence

Risk-based detection and investigation prioritization of potential
money-mule / intermediary accounts in transaction networks.

- **Concept overview**: [`CONCEPT.md`](CONCEPT.md)
- **Execution plan** (dataset gate, ablation matrix, metrics, deliverables,
  week-by-week): [`PLAN.md`](PLAN.md)
- **Agent/contributor context**: [`CLAUDE.md`](CLAUDE.md)

## Status

Scaffold + Week 1 data-acquisition stage. Dataset validation gate not yet
scored.

| Area | Status |
|------|--------|
| Repo scaffold (`configs/`, `docs/`, `src/`, `app/`, `tests/`, `reports/`) | Done |
| Dataset acquired (IBM AMLworld HI-Small, LI-Small) | Done — see `docs/data_catalog.yml` |
| `docs/data_catalog.yml`, `docs/data_dictionary.md` | Filled in from the real downloaded files |
| `docs/labeling_protocol.md` | Typologies confirmed (8/8), exact label rule still TODO |
| `docs/feature_dictionary.md` | Feature names listed, definitions/columns still TODO |
| **Week 1 dataset validation gate** (`reports/dataset_gate.md`) | **PASS** — 10/10 automated checks pass on both HI-Small and LI-Small |
| `src/data/parse_patterns.py`, `src/data/validate.py` | Implemented and tested (`tests/test_data_validation.py`) |
| Other `src/**/*.py` modules (labels, features, models, evaluation, visualization) | Stubs only (docstring + TODO), no implementation |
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

Next step: run the Week 1 dataset validation gate and fill in
`reports/dataset_gate.md`.
