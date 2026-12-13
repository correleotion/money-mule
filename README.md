# AML Investigation Prioritization System

An end-to-end machine-learning and graph-analytics system that ranks accounts for AML investigation. It combines cutoff-safe transaction behaviour, temporal features and network structure with an investigator-facing React workspace.

> This is a research prototype built on synthetic IBM AMLworld data. A high score is an investigation priority, not a probability of crime or evidence that a person is a money mule. Human review is required.

![Account-level activity by proxy label](reports/figures/account_activity_by_label.png)

## Why this project matters

AML teams cannot investigate every alert. The useful question is not “can a model classify suspicious activity?” but “with capacity to review 100 accounts, which accounts should investigators see first?”

This project treats that as a temporal account-ranking problem and reports Average Precision plus Precision, Recall and Lift at fixed review capacity.

## Result

The frozen HI-Small model is a Random Forest trained on 67 transaction and temporal-behavioural features with SMOTE applied to training only.

| One-shot test result | Value |
|---|---:|
| Eligible accounts | 82,257 |
| Proxy-positive accounts | 41 |
| Average Precision | 0.052 [0.014, 0.156] |
| Positives found in Top 100 | 8 / 41 |
| Recall@100 | 19.5% |
| Lift@100 | 161× |

The transparent rule baseline found no positives in its Top 100. The model still missed most positives, especially STACK and CYCLE patterns. These are synthetic proxy labels, not confirmed real-world mules, and the used HI-Small test set must not be tuned on or scored again.

Full evidence: [final report](reports/final_report.md), [model card](docs/model_card.md), and [baseline/test report](reports/tree_baselines.md).

## System design

```mermaid
flowchart LR
    A[AMLworld ledger] --> B[Data quality gate]
    P[Laundering patterns] --> C[Temporal proxy labels]
    B --> D[4-day observation window]
    C --> E[1-day label horizon]
    D --> F[Transaction + temporal + graph features]
    F --> G[Train-only preprocessing]
    G --> H[Account risk ranking]
    E --> H
    H --> I[React investigation workspace]
    I --> J[Human review]
```

The split uses four observation days, one embargo day and one future label day. Features never use transactions after their observation cutoff. Preprocessing, FX rates and resampling are fitted on training data only.

[Open the editable Excalidraw workflow](docs/aml-investigation-flow.excalidraw).

## What I built

- A reproducible data-quality gate and parser for AMLworld transaction and laundering-pattern files.
- An account-level proxy-label design that excludes self-transfers and ambiguous account numbers shared across banks.
- Transaction, temporal-behavioural, account-graph and typed knowledge-graph feature pipelines with automated leakage checks.
- Random, rule, Logistic Regression, Random Forest and LightGBM comparisons with imbalance experiments, ablations, bootstrap intervals and error analysis.
- A React/Cytoscape investigation workspace backed by a read-only Python API and optional Neo4j graph store.
- A bounded-memory HI-Large follow-up that compares temporal training designs without modifying the official HI-Small baseline.

## Repository map

| Path | Purpose |
|---|---|
| `src/data/` | Validation, parsing, currency conversion and quality reports |
| `src/labels/` | Cutoff-safe proxy-label construction |
| `src/features/` | Transaction, temporal, account-graph and KG features |
| `src/models/` | Training, ablation and temporal experiments |
| `src/evaluation/` | Ranking metrics, uncertainty and error analysis |
| `src/visualization/` | Read-only investigation API and catalog |
| `app/web/` | Primary React/Cytoscape workspace |
| `tests/` | Label, leakage, feature, model and API checks |
| `reports/` | Frozen results and supporting evidence |

The Streamlit files under `app/` are retained as historical prototypes. The React workspace is the only current dashboard.

## Explore without raw data

The public repository includes the research reports, figures, notebooks and frontend source. The full dashboard catalog is not committed because it is about 2.4 GB. Until a compact release bundle is attached, the fastest tour is:

1. Read the [final report](reports/final_report.md).
2. Inspect the [capacity curve](reports/figures/capacity_curve.png).
3. Review the [labeling protocol](docs/labeling_protocol.md) and [leakage controls](docs/leakage_controls.md).
4. Build and test the React frontend:

```bash
cd app/web
npm ci
npm run build
npm test
```

### Full local workspace

Maintainers or collaborators with the catalog/demo bundle can run:

```bash
python scripts/run_demo.py
```

The command creates an isolated environment, starts the read-only server and opens `http://127.0.0.1:8765`. The required catalog bundle is distributed separately with a SHA-256 checksum; raw AMLworld files are not included.

## Reproduce the research pipeline

Requirements: Python 3.10–3.13 and a Kaggle account authorized to download the IBM AMLworld dataset.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
python -m pytest
```

Download the dataset according to [data/README.md](data/README.md), then follow the notebooks in numeric order. Raw, interim and processed datasets are gitignored. Exact configurations are versioned under `configs/`; recorded runtime versions and result manifests accompany the HI-Large evidence packs.

## Methodology safeguards

- Proxy positives describe simulated intermediary-like behaviour, not legal ground truth.
- Direct laundering fields, pattern membership, typology and future activity are forbidden model inputs.
- Account IDs are join keys only, never predictive features.
- Top-K metrics handle score ties without label-dependent row ordering.
- Bootstrap intervals are conditional on fixed models and observed accounts; they do not include every source of training or temporal uncertainty.
- The HI-Small test was evaluated once after model selection. New work requires a fresh temporal validation/holdout plan.

See [CONCEPT.md](CONCEPT.md), [PLAN.md](PLAN.md), and [docs/leakage_controls.md](docs/leakage_controls.md) for the full design.

## Known limitations

- AMLworld is synthetic and may not transfer to real banking populations.
- Proxy labels are derived from simulator patterns and are not confirmed mules.
- Positive counts are small, so uncertainty intervals are wide.
- The full catalog is too large for ordinary Git and the compact public demo bundle is not yet attached.
- The React workspace does not yet expose every SHAP and calendar-analysis view available in the research reports.

## Responsible use

This system is for investigation prioritization and research. Do not use its score as the sole basis for blocking an account, reporting a person, or taking legal or financial action. Production use would require institution-specific validation, governance, monitoring, access controls and human oversight.

## Data and code licenses

Source code is licensed under the [MIT License](LICENSE). IBM AMLworld data is not included and remains under its own CDLA-Sharing-1.0 terms. See [docs/data_catalog.yml](docs/data_catalog.yml) for provenance and checksums.
