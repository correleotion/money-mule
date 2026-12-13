# Model Card — Frozen HI-Small Ranking Model

## Intended use

Rank accounts for human AML investigation under a fixed review capacity. The model is a research prototype using synthetic data and proxy labels. It must not be used as proof of wrongdoing or as the sole basis for an adverse action.

## Model

- Name: E3 Random Forest + SMOTE 2,250
- Estimator: `RandomForestClassifier`
- Trees: 300; minimum samples per leaf: 5; features per split: square root
- Seeds: 42, 43 and 44; test scores averaged across seeds
- Inputs: 67 account-level transaction and temporal-behavioural features
- Resampling: SMOTE to 2,250 positive training rows, training split only

The model was selected on validation and then evaluated once on the frozen HI-Small test. It must not be tuned against or rescored on that test.

## Data and temporal design

- Dataset: IBM AMLworld HI-Small, synthetic
- Unit: eligible account number
- Observation: four days; embargo: one day; label horizon: one future day
- Train: observe Sep 1–4, label Sep 6, 2022 — 141,366 rows / 45 positives
- Validation: observe Sep 3–6, label Sep 8 — 82,412 / 52 positives
- Test: observe Sep 5–8, label Sep 10 — 82,257 / 41 positives

Positive labels are proxy intermediary roles derived from synthetic laundering patterns. Negative accounts must be observed in both directions and never occur in a laundering attempt. Ambiguous account numbers occurring at multiple banks are left unlabeled.

## One-shot test performance

| Metric | Value | Conditional 95% interval |
|---|---:|---:|
| Average Precision | 0.052 | [0.014, 0.156] |
| Hits@100 | 8 | [3, 14] |
| Precision@100 | 8.0% | — |
| Recall@100 | 19.5% | — |
| Lift@100 | 161 | — |

The transparent Rule B baseline has AP 0.0013 and zero hits in its Top 100. Intervals condition on frozen scores and observed class counts; they exclude training, selection, network and temporal uncertainty.

## Feature and leakage controls

- Features use observation-window transactions only.
- FX rates, imputation, scaling and resampling are fitted on training only.
- Labels, pattern IDs, typology, laundering fields, future transactions and raw identifiers are forbidden inputs.
- E5 ablations remove label-adjacent behavioural columns as a circularity check.
- Label-shuffle models collapse near the random floor.

See [leakage_controls.md](leakage_controls.md) and [feature_dictionary.md](feature_dictionary.md).

## Limitations

- Synthetic transactions and proxy labels may not transfer to real banks.
- Only 41 test positives produce wide uncertainty intervals.
- Validation was used for selection and is optimistic relative to test.
- The model misses most positives and struggles particularly with STACK and CYCLE patterns.
- Scores are rankings, not calibrated probabilities.
- No fairness claim is possible because the dataset lacks appropriate protected attributes and real-world outcome labels.

## Human oversight

Investigators must review transaction context and graph evidence before any decision. Institutions considering real use must perform fresh temporal validation, calibration, governance review and ongoing drift monitoring.

## Evidence

- [Final report](../reports/final_report.md)
- [Frozen baseline and test evaluation](../reports/tree_baselines.md)
- [Proxy-label protocol](labeling_protocol.md)
- [Robustness report](../reports/robustness.md)
- [Error analysis and explainability](../reports/explain_and_robustness.md)
