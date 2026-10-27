# HI-Large September Plan B

Poom selected B on 2026-10-27, to be completed before reconsidering C.
This decision follows the already observed September validation results;
it is not study-start preregistration. Test observation is Sep 5-8, 2022,
Sep 9 is embargo, and the label day is Sep 10. November remains reserved.

The September reference is
`data/processed/hi_large_experiment/20261019_031756_011235/`.
Keep it intact, along with Small, signed audit records, August, and C.
The user's existing notebook edits are independent of this workflow.

## Execution

Run from the repository root with the project Python. On Windows replace
`python` with `.venv/Scripts/python.exe` if needed.

```powershell
python -u -m src.models.hi_large_september --stage prepare
python -u -m src.models.hi_large_september --stage audit
python -u -m src.models.hi_large_september --stage validation
python -u -m src.models.hi_large_september --stage review
python -u -m src.models.hi_large_september --stage test-features
python -u -m src.models.hi_large_september --stage test
python -u -m src.models.hi_large_september --stage report
```

Validation reconstruction may run while preparation is in progress: it reads
only the frozen September train/validation artifacts. The audit adds Rule B
validation metrics when reconstruction has finished; if validation finishes
after audit, it reads the saved Rule B scores itself.

Preparation hashes the complete 17 GB source and matches both the September
reference and the earlier full-source audit ZIP before reusing that audit's
row count, daily activity, and data-quality checks. Native `rg` extracts exact
observation dates; Arrow validates all selected timestamps/amounts/missing values.
Ownership bank/account pairs must have exactly the same ambiguous-number set
as the earlier full-transaction audit. This reuses a verified full-source audit,
rather than claiming a new parse of all 179.7 million rows.
Observation rows are partitioned by target account;
each partition retains both directions and all counterparties for its accounts.
Preparation must finish before audit or test-feature generation starts. Do not
launch two preparation processes over the same work directory. Incomplete
partitions need inspection rather than an automatic restart. Verified preparation
lives in `data/interim/hi_large_september/arrow_prepare/`; partial files from the
slower original/full-scan preparers are retained but never reused. Python
dependencies include PyArrow; the native `rg` executable must be available.

## Gates and reproducibility

- `ambiguity_summary.csv` covers train, validation, and test. Any excluded
  eligible proxy positive blocks automatic test scoring. Audit/reconstruction
  can still finish, so any required coverage decision has concrete evidence.
- Bank identities, excluded eligible accounts, and high-flow flags are exported.
  A high-flow flag uses the retained population's P99 flow; its amount may
  merge banks and is not evidence of a single bank account or laundering.
- Reconstructed September labels and validation ledger counts/flow must match
  the reference. Rule B ranks unique (bank, account) counterparties.
- Models use saved train inputs and saved train-only preprocessing/FX. Each
  reconstructed baseline/SMOTE seed must reproduce the entire saved validation
  score vector within absolute tolerance 1e-12. No train+validation refit.
- The six original <=3-transaction validation positives have raw features,
  per-seed/mean rank ranges, threshold, typology metadata, and SHAP evidence.
  SHAP additivity is checked; explanations are not causal conclusions.
- Model and reference hashes are checked before test scoring. An exclusive
  `test_started.txt` marker prevents a second scoring attempt. An interrupted
  scoring run needs inspection; do not delete the marker to retune or rerun.
- Report/bootstrap can be regenerated from completed, hashed test scores
  without scoring or fitting again.

The initial October 27 audit completed its data checks and saved the passing
gate, then failed while formatting Markdown because optional `tabulate` was
absent. The renderer now has no such dependency; `--stage review` regenerated
the pre-test report from those saved checks. The original failed timing entry
is retained, rather than relabelled as successful. No test was scored during
that failure or its report recovery.

## Interpretation

Main comparison is seed-mean SMOTE AP minus Rule B with 500 paired,
class-stratified account bootstrap draws, seed 42. The existing criterion is
a strictly positive lower 95% bound. Report baseline RF and all three seeds,
Top-25/50/100, sparse counts, and a 200-ranking random baseline (seed 0).
No Small thresholds apply to Large. Sparse remains <=3 external transactions.

The output population excludes ambiguous account numbers and unlabeled accounts.
Zero proxy-positive loss does not establish unbiased population coverage or
Large Dataset Gate 10/10. Labels are synthetic Option B/E proxies, and negative/
unknown eligibility uses full-period attempt membership. Observation windows
overlap and dates are close. Bootstrap intervals fix scores and class counts;
they omit training/selection uncertainty and network/time dependence.

Outputs are under `data/processed/hi_large_september/`, caches/models under
`data/interim/hi_large_september/`, and the final report is
`reports/hi_large_september_completion.md`. These new data/cache directories
remain ignored by Git. Nothing is committed, pushed, or sent to another person
by this workflow.
