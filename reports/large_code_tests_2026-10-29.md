# Large code checks — 2026-10-29

Requested scope: code tests, not a new held-out model evaluation.

Command (project `.venv`):

```bash
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m pytest -q tests/test_hi_large_experiment.py tests/test_hi_large_calendar.py tests/test_hi_large_calendar_data.py tests/test_hi_large_calendar_execution.py tests/test_hi_large_september.py tests/test_hi_large_notebook.py tests/test_calendar_training.py
```

Result: **24 passed in 23.55 seconds**, four existing warnings (three SHAP
deprecations and one joblib CPU-core detection fallback). Tests include the
small-fixture calendar lifecycle, diagnostics, checkpoint resume, preprocessing
and SMOTE equivalence. They do not rerun the 179-million-row Large pipeline.

Additional UI regression: `tests/test_dashboard_ui.py` **1 passed in 0.92s**.
Streamlit AppTest checked all six investigation navigation pages, searching by
account ID, an empty search and account details. Both dashboards were opened in
Chrome and visually inspected. On this machine Calendar summary metrics load
from tracked evidence, but Calendar account scores are absent; the queue shows
an explicit message. SHAP model fitting, network rendering and transaction-load
buttons were not triggered in this UI check. No test split was scored.
