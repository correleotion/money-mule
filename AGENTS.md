# AGENTS.md

Short handoff for any AI coding agent. `CLAUDE.md` is the source of truth (progress log,
status, open decisions); then `README.md` -> `PLAN.md` -> `CONCEPT.md`. Keep the two files
consistent; if they disagree, `CLAUDE.md` wins.

## Non-negotiable framing
- Account-level AML risk ranking / investigation prioritization. Labels are proxy-positive,
  never "confirmed mule". Business metrics (PR-AUC/AP, Precision/Recall/Lift@K) over accuracy.
- No feature may use Patterns, typology, attempt membership, `Is Laundering`, proxy labels, raw
  identifiers or transactions after the observation cutoff. Branch, device, IP, phone and address
  data do not exist in this dataset; never invent them.
- Keep the dashboard disclaimer text (PLAN.md Section 14) verbatim wherever a score is shown.

## Environment
- Python in project-local `.venv` (do not pip install into system Python). Raw data in `data/raw/`
  and all of `data/processed/` are gitignored; regenerate locally.
- Tests: `.venv/bin/python -m pytest -q` (latest: 50 passed, 1 skipped).
- Commits: small, scoped; never commit datasets.

## State as of 2026-10-18
- Data: IBM AMLworld HI-Small. Option-E labels. Rows / positives: train 141,366 / 45,
  validation 82,412 / 52, test 82,257 / 41.
- Feature sets: E2 33, E3 67, E4a 73 (+Account graph), E4b 81 (+Entity/Bank KG), E5 variants
  48/54/62 (drop label-adjacent behavioral columns).
- Baselines on validation: random AP 0.0007; E1 rule B (`unique_all_counterparties`) AP 0.002,
  no hits in Top 100. RF/LightGBM reach AP about 0.10-0.19 and 11-13 of 52 positives in Top 100.
- **Test set was scored once** (frozen arms): E3 RF + SMOTE 2,250 AP 0.052, 8 of 41 in Top 100;
  E2 models weaker; rule B 0.0013. Do not re-score after changing config, features or training
  data: that makes test a selection set.
- E6: Option A labels give 49 / 52 / 39 positives, nearly the same accounts as Option B, so it is a weak
  stress test; AP is unchanged within noise. Label-shuffle fits fall to the random floor.
- Error analysis: 40 of 52 validation positives are outside the top 100, mainly STACK (22/25) and
  CYCLE (13/15). SHAP's top feature is `recent_vs_earlier_window_change` (label-adjacent column).
- Final model for the dashboard and explanations: E3 RF + SMOTE 2,250 (frozen before the test run).
- Findings: Account graph features add AP; Entity/Bank KG features add about zero over them;
  E5 variants score at least as well as full sets; RF default hyperparameters are best of the
  grid; more oversampling than 2,250 hurts and distorts scores.

## Where things are
| Topic | Files |
|---|---|
| Labels | `src/labels/`, `docs/labeling_protocol.md`, `reports/proxy_label_summary.md` |
| Features | `src/features/{transaction,temporal_behavior,network,kg}.py`, `docs/feature_dictionary.md` |
| Models and ablation | `src/models/`, `configs/tree_baselines.yml`, `reports/tree_baselines.md`, `reports/tree_ablation.md` |
| Explainability, E6, dashboard | `src/models/{explain_and_errors,e6_label_robustness}.py`, `src/visualization/dashboard_data.py`, `app/streamlit_app.py`, `reports/{explain_and_robustness,final_report}.md` |
| Metrics | `src/evaluation/metrics.py` (tie-safe Top-K), `uncertainty.py` (paired bootstrap) |

Run order: notebook 03 (features, about 20-30 min) -> `python -m src.features.kg_tables` ->
`python -m src.models.tree_baselines` -> `tree_uncertainty` -> `tree_ablation --stage ablation|tuning`.
Then `python -m src.models.e6_label_robustness` and `python -m src.models.explain_and_errors`
(both validation only; about 6 and 4 minutes), and `streamlit run app/streamlit_app.py`.
`tree_test_eval` is one-shot; do not rerun casually.

## Open decisions (team, not agents)
- Second train snapshot (45 -> 85 positives): not added; needs a fresh evaluation plan.
- Human review of the final report wording and of the SHAP top cases.
- Advisor sign-off on Option E is not recorded; do not invent it.

## Done since the first handoff
E6 (Option A, near-identical labels), label-shuffle, error analysis, SHAP, dashboard
(`streamlit run app/streamlit_app.py`, validation only) and `reports/final_report.md`.

## Next
Review wording in `reports/final_report.md`; team decision on a second train snapshot (needs a fresh
evaluation plan); optional richer graph features for STACK/CYCLE; check slides for stale EDA figures.
