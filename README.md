# Money Mule Intelligence

Risk-based detection and investigation prioritization of potential
money-mule / intermediary accounts in transaction networks.

- **Concept overview**: [`CONCEPT.md`](CONCEPT.md)
- **Execution plan** (dataset gate, ablation matrix, metrics, deliverables,
  week-by-week): [`PLAN.md`](PLAN.md)

## Status

Scaffold stage — Week 1 dataset validation gate not yet run. See
`reports/dataset_gate.md`.

## Repository layout

```
configs/      dataset / feature / experiment configuration
data/         raw / interim / processed data (not committed)
docs/         data dictionary, feature dictionary, labeling protocol,
              leakage controls, model card
notebooks/    EDA, data-gate, error-analysis notebooks
src/          data, labels, features, models, evaluation, visualization
app/          Streamlit investigation dashboard
tests/        leakage / split / label tests
reports/      dataset gate, EDA memo, experiment results, final report
slides/       final presentation
```

## Quickstart

TODO — populated once Week 1 dataset access and validation are complete.

```bash
pip install -e .
```
