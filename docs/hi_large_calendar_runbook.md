# HI-Large Plan C execution

Historical validation workflow below. The separate November holdout was evaluated
on 2026-11-15 using the saved models after an explicit coverage decision; see
[test results](../reports/hi_large_calendar_test.md) and
[coverage decision](hi_large_calendar_test_coverage_decision.md). The November
test is now used. Original validation artifacts retain their historical status.

Poom authorized C on 2026-10-27 after completing B. The October 20 protocol
and `configs/hi_large_calendar.yml` remain the design. Compare one versus four
train snapshots on the same October 10 validation, not B versus C scores.
Keep October 30-November 2 observation / November 4 label reserved: do not
build features, inspect label counts or score that test in this experiment.

## Commands

Run from repository root with `.venv/Scripts/python.exe` on Windows (or the
project Python on other platforms):

```powershell
python -u -m src.models.hi_large_calendar_data --stage prepare
python -u -m src.models.hi_large_calendar_data --stage profile
python -u -m src.models.hi_large_calendar_data --stage features --workers 2
python -u -m src.models.hi_large_calendar --stage evaluate
python -u -m src.models.hi_large_calendar --stage diagnostics
python -u -m src.models.hi_large_calendar --stage report
```

`--stage all` on the model module runs evaluation and diagnostics in sequence.
Completed score checkpoints are reused only if signatures and score hashes
match. The `report` stage does not fit models. Never run competing data/fit
processes over the same output directories. Failed/incomplete preparation
requires inspection; completed feature partitions and fit checkpoints can resume.
The optional `profile` stage computes and caches partition 0, measuring its peak
working set. The initial execution measured about 0.65 GB and used four workers
with about 4.1 GB available; this choice is recorded in execution_resources.json.
The two-worker command above is a conservative default, not a sampling change.

## Preserved design

- Train labels Sep 5/12/19/26, 2022; validation observation Oct 5-8 / label Oct 10.
- Same 67 transaction/temporal inputs, Option B/E and ambiguity exclusion.
- FX is fitted only to the first train observation (Aug 31-Sep 3).
- Median imputation and standard scaling are fitted separately on each arm's
  training rows. Validation is transformed only; no validation resampling.
- All eligible negatives and all training account-time rows are retained.
  Repeated accounts and unique positive accounts are counted separately.
- RF 300 trees, leaf 5, sqrt; SMOTE 2,250; seeds 42/43/44; sparse <=4.
- Primary endpoint: four-minus-one AP using seed-mean scores, 500 paired,
  class-stratified account bootstrap draws, seed 42. Claim a gain only when
  the lower 95% bound is positive AND every seed's AP improves.
- Always report Top-25/50/100, sparse retrieval, Rule B and random (200 draws,
  seed 0). Five train-label permutations 1001-1005 use RF/SMOTE seed 42.

## Execution and verification

Preparation reuses B's verified exact-date extractor, directing it to separate
C paths and passing only the five configured snapshots. It hashes the complete
source before reusing the full-source data audit. The reserved test is not
passed to extraction or feature generation. Source metadata comes from the
unchanged verified Large reference; B's trained model/preprocessing are not
used in C. Global qualification evidence is reused only after matching source
signatures; its full-period membership is the existing negative-label policy.

Feature workers own disjoint target-account hash partitions, retaining complete
counterparty evidence for each target. Partition caches, frozen config, feature
source signatures and final table hashes prevent mixing incompatible runs.
Snapshot IDs must be unique; conflicting labels across training snapshots fail.
Exclusion losses are reported per snapshot rather than borrowed from B.

Memory-bounded training uses disk-backed float64 arrays. Column-wise fitted
median/scaler statistics match the ordinary train-only pipeline within numeric
tolerance in tests. SMOTE's class-1 neighbor graph and RNG do not depend on
class-0 rows: generate the same synthetic class-1 points using the public
sampler, then append them after every original row in original order. Tests
verify exact equality to full resampling for seeds 42/43/44, including every
negative. This is an allocation change, not negative subsampling. RF uses at
most eight parallel jobs, reduced to four when available RAM is below 2 GB
(or resource telemetry is unavailable); tree settings/seeds are fixed. Each
checkpoint records the actual concurrency.

`runtime_versions.json` freezes Python, NumPy, pandas, sklearn, imblearn and
PyArrow versions; later stages refuse to mix checkpoints after an environment
change. Protected reference hashes cover B scores/metadata, Small feature files,
the signed human audit and the unchanged C configuration.

Each seed/permutation stores its score vector, input/preprocessing signature,
score hash, duration and original/resampled counts. Original training rows and
SMOTE counts must satisfy 5 < positives < 2,250; otherwise stop and report the
incompatibility rather than automatically changing the frozen target.

Outputs: `data/processed/hi_large_calendar/`; cache/models/arrays:
`data/interim/hi_large_calendar/`; report: `reports/hi_large_calendar.md`.
The report stage also exports aggregate CSV/JSON, bootstrap draws, checkpoint
metadata and hash provenance under `reports/hi_large_calendar_evidence/` for
review/commit without rerunning models. Its manifest records every exported
file's size and SHA256. Full account score vectors and model binaries are not
included in that small evidence bundle.
Raw data, cache, model binaries and large result arrays remain ignored by Git.
No automatic commit, push or reserved-test scoring is part of this workflow.

## Interpretation

More snapshots change temporal coverage, repeated rows and both class counts.
This is not causal isolation of the number of independent positives. Conditional
account intervals omit training/selection uncertainty and time/network dependence.
Labels are synthetic proxies, and ambiguity/unlabeled accounts are excluded.
Five label shuffles are a diagnostic, not proof that leakage is impossible.
Signed manual audit is separate from automated Dataset Gate completeness.
