# HI-Medium preliminary profile — 2026-10-19

The real downloaded files were scanned successfully. **Update: the user has now
completed the real-data feature/model run; see `reports/hi_medium_experiment.md`.**
The counts below describe the initial profile. The single experiment entry point is
`notebooks/10_hi_medium_experiment.ipynb`; it reuses existing `src/` functions.

## Checked local data

- 31,898,238 transactions and 2,076,999 distinct account numbers.
- 2,756 laundering attempts, covering all eight existing typologies.
- 24 account numbers occur at multiple banks and are excluded from labels.
- Transaction file: 3,031,783,420 bytes. Patterns: 2,310,583 bytes.
- An accidental leading Thai character was removed from the Patterns filename;
  file content was unchanged. Accounts file is present but not required by E3.
- Local SHA256 hashes are in `docs/data_catalog.yml` and the run manifest;
  they are not an independent upstream checksum verification.

## Option-E population

Identical dates and window lengths to existing HI-Small train/validation:
train observation Sep 1–4, label Sep 6; validation observation Sep 3–6,
label Sep 8; one embargo day each. Self-transfers do not count as external
inbound/outbound evidence. Patterns define labels/excluded negatives, never X.
Ambiguous account detection uses transaction-bank pairs across all chunks.

| Dataset | Split | Rows | Positive | Negative | Positive rate |
|---|---|---:|---:|---:|---:|
| HI-Small | Train | 141,366 | 45 | 141,321 | 0.0318% |
| HI-Small | Validation | 82,412 | 52 | 82,360 | 0.0631% |
| HI-Medium | Train | 562,984 | 247 | 562,737 | 0.0439% |
| HI-Medium | Validation | 327,935 | 203 | 327,732 | 0.0619% |

Medium sparse accounts (<=3 external transactions): train 18 positives / 51,398
negatives; validation 24 / 6,956. There are more real proxy-positive examples
than Small, but imbalance is still severe and the sparse-ranking error has not
been tested. Counts do not establish model improvement.

## Coverage and interpretation

The source has transactions Sep 1–28. Main activity runs through Sep 16; it falls
from 3,021,866 on Sep 16 to 2,020 on Sep 17 and continues into a small tail.
Sep 1 is also a high-volume day (4,465,985). Existing early-date windows avoid
the tail but do not automatically resolve all simulation artifacts. The new
dataset has not completed its manual audit or all dataset-gate checks.

Keeping four-day observations tests the same E3 pipeline on a different simulated
population. It does **not** train on all 31.9 million transactions or isolate
training-set size as the cause of any future score difference. The population,
positive rate, and typology mix can change. Do not apply Small's 57 sparse-FP /
12 hit success thresholds to Medium. Test is not scored.

## How to run

Select the repository `.venv` Python kernel and open notebook 10. `MODE = 'profile'`
is the default; Run All scans coverage, builds labels and saves counts. This
profile has already been executed on the real data. For modeling, change MODE
to `'experiment'` and Run All: E3 67 columns, train-only FX/median/scaling, RF
300 trees/leaf 5/sqrt, seeds 42/43/44, four balancing arms. Bootstrap/SMOTE
target 2,250 positive rows; class-weight arm uses weight 5. Unchanged baseline
uses neither resampling nor increased class weight.

The fixed 2,250 target reproduces the previous configuration, but it is about
9.1 times Medium's 247 original positives versus 50 times Small's 45; the
post-resampling positive-to-negative ratios also differ. It does not equalize
class emphasis across datasets. A separate ratio-matched experiment would be
needed to isolate that factor; no extra ratios are searched in this notebook.

The notebook saves per-seed/ensemble metrics and scores, 500 paired conditional
validation bootstrap draws, Top-100 and Top-0.1% results, and descriptive Small /
Medium tables. Cross-dataset comparisons are unpaired. No test scoring or main
model replacement occurs. Each run gets a new output directory. Feature extraction
still materializes one observation window and may need substantial RAM: the
train window contains 9,146,808 raw transactions and validation 5,517,254.

Real profile outputs: `data/processed/hi_medium_experiment/20261019_003446_661159/`.
Model-stage execution was verified with synthetic CSV/Patterns fixtures, not
with real Medium data. Tests also check streaming ambiguity, reference label
agreement, observation cutoffs, train-only medians, and independent populations
and review capacities in the cross-dataset table.
