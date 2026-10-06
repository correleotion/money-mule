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
| E. Do not count self-transfers as inbound/outbound evidence (see below) | 46 / 141,324 | No |

Effect of D on every snapshot (last 3 days = Sep 2–4 / 4–6 / 6–8):

| Snapshot | Label 1 before → after | Label 0 before → after | Label 0 removed |
|---|---|---|---:|
| Train | 83 → 77 | 395,651 → 265,870 | 32.8% |
| Validation | 55 → 55 | 84,512 → 84,434 | 0.1% |
| Test | 41 → 41 | 84,362 → 84,275 | 0.1% |

The rule uses only transaction activity (no labels), is the same for both
classes and all snapshots, and barely changes validation/test.

Status: not decided. The choice is now between D and E (see the next
section and "Comparison" below).

#### Why these accounts pass the in+out check: self-transfers

The in+out check marks an account as inbound if it appears as a receiver and
as outbound if it appears as a sender. A self-transfer (sender = receiver)
satisfies both with one transaction, even though no money moves to another
account. The code does not handle this case on purpose; it was not a team
decision.

- Self-transfers: 591,212 of 5,078,345 transactions (11.6%). By payment
  format: Reinvestment 481,056, ACH 71,347, Bitcoin 26,317, Cheque 6,066,
  Credit Card 4,176, Cash 1,455, Wire 795.
- Of the 129,781 quiet train label-0 accounts, 128,429 (99.0%) pass in+out
  only because of a self-transfer. Validation and test have none.
- Self-transfers are almost never laundering: 11 of the 5,177 laundering
  transactions (0.2%). Every Reinvestment transaction (481,056) is a
  self-transfer, and none is laundering.
- In graph theory a self-loop counts toward both in-degree and out-degree,
  which is what the code does. The in+out rule, however, is meant as
  evidence of money flowing in from and out to other accounts.
- At least one other HI-Small project drops self-transfer rows
  ([Rutu-RD/aml-transaction-detection](https://github.com/Rutu-RD/aml-transaction-detection));
  it is an individual project, not a peer-reviewed standard.

Examples (all transactions of each account):

- `80004A040`, train label 0: Sep 1 self-transfer (Reinvestment) plus one
  Cheque out on Sep 1, nothing else. D removes it.
- `800042A10`, train label 0: four transactions on Sep 2 (two self-transfer
  ACH, two out). D keeps it.
- `80B8C9580`, train label 1: only a Sep 1 self-transfer (Reinvestment) in
  Sep 1–4, then receives laundering funds Sep 5 and forwards them Sep 6. It
  qualifies as an intermediary, but the observation window has almost
  nothing to predict from. D removes it.

#### Comparison: D versus E

| Snapshot | D: label 1 / 0 | E: label 1 / 0 |
|---|---|---|
| Train | 77 / 265,870 | 46 / 141,324 |
| Validation | 55 / 84,434 | 52 / 82,360 |
| Test | 41 / 84,275 | 41 / 82,216 |

- **E** fixes the root cause with one rule, and it also removes the Sep 1
  problem: adding D on top of E changes only about 1,000 label-0 accounts.
  The cost is 31 more lost train positives than D. Those positives show only
  a self-transfer in the observation window (like `80B8C9580`), so they give
  the model almost nothing to learn from.
- **D** keeps more positives but adds a second rule and leaves the
  self-transfer gap in place.
- Leaning: E (more principled). To be confirmed with the advisor.
- The same gap exists in `src/labels/build_proxy.py` (lines 172–174), so the
  full-period EDA labels (735 positives) also count self-transfers. If E is
  chosen, decide whether to rebuild that table too.

#### What the dataset paper says

Altman et al., "Realistic Synthetic Financial Transactions for Anti-Money
Laundering Models", NeurIPS 2023 Datasets and Benchmarks (the IBM AMLworld
source paper):

- HI-Small spans 10 days (Table 4), matching Sep 1–10.
- The authors use a 60/20/20 temporal train/validation/test split over
  transactions, for transaction-level classification (not account-level
  ranking). Their train split would also contain Sep 1.
- Payment formats, including Reinvestment, are counted (Table 5) but not
  explained. Self-transfers and a start-up spike are not mentioned. Asked
  about errors or noise, the authors answer "Not to the knowledge of the
  authors." The Sep 1 spike and the self-transfer effect are therefore our
  own observations, and calling Reinvestment "returns credited to the same
  account" is our interpretation.

#### Reproduce and help

All numbers come from `notebooks/02_eda.ipynb` Part 2 step 5 (5.1 daily
transactions, 5.2 quiet accounts by label, 5.3 self-transfers, 5.4
examples). The label code is `src/labels/snapshot.py`; both open rules are
options (`count_self_transfers=False` gives E, `recent_activity_days=3`
gives D), and `tests/test_snapshot_labels.py` pins the counts for each.
Team input needed on:

1. D or E (leaning E, to be confirmed with the advisor on 2026-10-07).
2. If E: rebuild the full-period EDA label table as well?
3. Any better fix for the Sep 1 start-up effect.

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
