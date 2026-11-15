# HI-Small Data Quality handoff

The three Parquet files in this directory contain a run over the complete
`HI-Small_Trans.csv` snapshot (5,078,345 transaction records, 11 columns).
Each run covers the raw transactions file. The rule set checks required
values, minute-resolution timestamps, finite non-negative amounts, known
currencies and payment formats, and a binary laundering flag. Bank and
account IDs are read as strings and checked for presence. Cross-file account
matching and the patterns file are outside this run's scope.

The [SquishyEngine tutorial](https://colab.research.google.com/drive/14G6zU5S_TweC5DnVfmsszEYauQDUEoUj)
provides the Monad rules, fallback behavior, and execution log model used by
the runner. The currency list is scoped to the 15 values observed in the
HI-Small baseline. Payment formats come from the existing feature code.

## Read the tables

From the project root, with `pandas` and `pyarrow` installed:

```python
from pathlib import Path

import pandas as pd

report = Path("hi_small_quality")
quality = pd.read_parquet(report / "quality_summary.parquet")
issues = pd.read_parquet(report / "top_issues.parquet")
steps = pd.read_parquet(report / "execution_steps.parquet")
```

| File | Fields beyond the common run metadata | Dashboard use |
| --- | --- | --- |
| `quality_summary.parquet` | `status`, `count`, `percent`, `rows_checked`, `columns_checked`, `values_checked`, `dataset`, `source_file` | Trend grouped by run date |
| `top_issues.parquet` | `column`, `rule`, `reason`, `failed_count`, `example_csv_line` | Top Issues |
| `execution_steps.parquet` | `column`, `step`, `rule`, `passed`, `failed`, `skipped`, `pass_rate_percent` | Execution Steps and a rule success chart |

Every table has string columns `run_id` (ISO 8601 timestamp with Bangkok
offset) and `run_date` (Bangkok date, YYYY-MM-DD). Select the same run across
all views. This delivery contains one run, so a run-date chart has one point.
For a run with no final failures, the Top Issues table has zero rows and
retains its schema. Show an empty state for that run.

Quality counts each checked cell once. Step counts are per rule, so each
configured rule's passed, failed, and skipped totals sum to `rows_checked`.
A skipped step was bypassed after the rule chain stopped. Its count is
excluded from `pass_rate_percent = 100 × passed / (passed + failed)`.
A step with no attempts has a null pass rate. A terminal failure contributes
one issue, attributed to the last failing rule. Example CSV record numbering
starts at 2, with the header counted as 1.

## Reproduce on a machine with the raw data

Run from the repository root, choosing a fresh output directory for each run:

```powershell
.\.venv\Scripts\python.exe -m src.data.hi_small_quality --output data/interim/hi_small_quality/run-01
```

The runner checks the header and expected record count, processes chunks, and
publishes the three tables together. The committed handoff contains aggregate
results and example row numbers. Raw transactions and the notebook's injected
error cases are outside the handoff.
