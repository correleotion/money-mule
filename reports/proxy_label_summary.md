# HI-Small Proxy Label Summary

Primary rule: Option B (typology-differentiated roles), documented in
`docs/labeling_protocol.md`.

Run date: 2026-09-10

Inputs:

- `data/raw/HI-Small_Trans.csv`
- `data/raw/HI-Small_Patterns.txt`

Output: `data/processed/HI-Small_proxy_labels.csv` (gitignored)

## Population summary

| Label status | Accounts |
|---|---:|
| Positive | 735 |
| Negative/unknown | 399,454 |
| Excluded: insufficient observability | 112,456 |
| Excluded: laundering non-intermediary | 2,435 |
| **Total** | **515,080** |

Among the 400,189 labeled accounts, proxy-positive prevalence is 0.1837%.
Across all accounts, proxy-positive prevalence is 0.1427%.

The 735 positives have at least one qualifying attempt. Their mean number of
qualifying attempts is 1.148, the median is 1, and the maximum is 13.

Positive accounts attributed by qualifying typology (an account may appear in
more than one row): SCATTER-GATHER 278, STACK 226, CYCLE 216,
GATHER-SCATTER 46, FAN-OUT 27, and FAN-IN 11.

Automated QA confirms that account IDs are unique, positive accounts have
both transaction directions and qualifying evidence, negative/unknown
accounts meet the observability rule, and excluded rows have no numeric
label. Timestamped qualification events are written by the EDA workflow for
future label-horizon construction.

The table above is the full-period label set, used for EDA and audit only.
It is not used as modeling labels.

## Snapshot (modeling) labels

Rule: `docs/labeling_protocol.md` Section 3.1. Windows: `configs/data.yml`.
Built in `notebooks/02_eda.ipynb` Part 2, step 4 (2026-10-06). Not yet moved
into `src/labels/`.

| Snapshot | Observation window | Label day | Qualified in horizon | In+out in window | Label 1 | Label 0 | Prevalence |
|---|---|---|---:|---:|---:|---:|---:|
| Train | Sep 1–4 | Sep 6 | 91 | 398,606 | 83 | 395,651 | 0.0210% |
| Validation | Sep 3–6 | Sep 8 | 109 | 86,040 | 55 | 84,512 | 0.0650% |
| Test | Sep 5–8 | Sep 10 | 92 | 85,964 | 41 | 84,362 | 0.0486% |

- "Qualified in horizon" counts accounts with an Option-B `qualified_at` on
  the label day. Those without both directions in the observation window are
  unlabeled (8 / 54 / 51).
- Accounts with both directions in the window that appear in some laundering
  attempt but did not qualify on the label day are unlabeled
  (2,872 / 1,473 / 1,561).
- Checks passed: account IDs are unique within each snapshot, and no account
  is both 1 and 0.
- Positives are few, so validation and test metrics will be noisy.

### Open issue: Sep 1 spike inflates the train snapshot (team decision needed)

Sep 1 has 1,114,921 transactions versus about 480,000 on a normal weekday,
most likely the simulator's start-up day. Only the train window (Sep 1–4)
includes it, so train has about 4.6× more in+out accounts than
validation/test. Of the train label-0 accounts, 71.9% are in+out only because
of Sep 1, and 32.8% have no transactions at all on Sep 2–4, compared with 7.2%
of label-1 accounts. A model could learn "quiet after day 1 = negative", which
does not hold in validation/test. This is not leakage; validation and test
are unaffected.

| Option | Train label 1 / 0 | Config change |
|---|---|---|
| A. Keep as is | 83 / 395,651 | No |
| B. Shift train to Sep 2–5 → Sep 7 | 39 / 115,405 | Yes |
| C. Stack two train snapshots (1–4→6 and 2–5→7) | 122 rows (119 accounts) / 511,056 | Yes |
| D. Keep windows; in every snapshot, drop accounts (both classes) with no transactions in the last 3 days of the observation window | 77 / 265,870 | No |

Effect of D on every snapshot (last 3 days = Sep 2–4 / 4–6 / 6–8):

| Snapshot | Label 1 before → after | Label 0 before → after | Label 0 removed |
|---|---|---|---:|
| Train | 83 → 77 | 395,651 → 265,870 | 32.8% |
| Validation | 55 → 55 | 84,512 → 84,434 | 0.1% |
| Test | 41 → 41 | 84,362 → 84,275 | 0.1% |

The rule uses only transaction activity (no labels), is the same for both
classes and all snapshots, and barely changes validation/test.

Proposed: D (same rule for all snapshots). Not decided yet.

## Reproducibility

Output MD5: `cf15e844f1b294b2a6dc031f0675a4dd`

Command:

```powershell
python -m src.labels.build_proxy `
  --transactions data/raw/HI-Small_Trans.csv `
  --patterns data/raw/HI-Small_Patterns.txt `
  --output data/processed/HI-Small_proxy_labels.csv
```

This is an account-level proxy label derived from synthetic laundering
patterns. It is not a confirmed money-mule determination.
