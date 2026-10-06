# HI-Small Proxy Label Summary

Primary rule: Option B (typology-differentiated roles), documented in
`docs/labeling_protocol.md`.

Run date: 2026-09-10, rebuilt 2026-10-06 with self-transfers excluded
(`docs/labeling_protocol.md` §3.1, decision 3)

Inputs:

- `data/raw/HI-Small_Trans.csv`
- `data/raw/HI-Small_Patterns.txt`

Output: `data/processed/HI-Small_proxy_labels.csv` (gitignored)

## Population summary

| Label status | Accounts (current) | Before 2026-10-06 |
|---|---:|---:|
| Positive | 735 | 735 |
| Negative/unknown | 164,923 | 399,454 |
| Excluded: insufficient observability | 346,987 | 112,456 |
| Excluded: laundering non-intermediary | 2,435 | 2,435 |
| **Total** | **515,080** | **515,080** |

The positives are the same 735 accounts as before. The change is that
234,531 former negative/unknown accounts had inbound and outbound evidence
only through self-transfers, and they are now insufficiently observed.

Among the 165,658 labeled accounts, proxy-positive prevalence is 0.4437%
(was 0.1837%). Across all accounts it is 0.1427% (unchanged).

The 735 positives have at least one qualifying attempt. Their mean number of
qualifying attempts is 1.146, the median is 1, and the maximum is 13.

Positive accounts attributed by qualifying typology (an account may appear in
more than one row): SCATTER-GATHER 278, STACK 226, CYCLE 216,
GATHER-SCATTER 45, FAN-OUT 27, and FAN-IN 11.

Automated QA confirms that account IDs are unique, positive accounts have
both transaction directions and qualifying evidence, negative/unknown
accounts meet the observability rule, and excluded rows have no numeric
label. Timestamped qualification events are written by the EDA workflow for
future label-horizon construction.

The table above is the full-period label set, used for EDA and audit only.
It is not used as modeling labels.

## Snapshot (modeling) labels

Rule: `docs/labeling_protocol.md` Section 3.1. Windows: `configs/data.yml`.
Built by `src/labels/snapshot.py` (`build_all_snapshot_labels`).

**Current labels (option E, the default since 2026-10-06):** label 1 =
45 / 52 / 41, label 0 = 141,321 / 82,360 / 82,216 (train / validation /
test). The table below is the **original rule**, before self-transfers were
excluded. It is now `count_self_transfers=True` and kept for comparison. The
first notebook version (`notebooks/02_eda.ipynb` Part 2, step 4) does not
exclude shared account numbers (train label 0 = 395,651 there).

| Snapshot | Observation window | Label day | Qualified in horizon | In+out in window | Label 1 | Label 0 | Prevalence |
|---|---|---|---:|---:|---:|---:|---:|
| Train | Sep 1–4 | Sep 6 | 91 | 398,606 | 83 | 395,647 | 0.0210% |
| Validation | Sep 3–6 | Sep 8 | 109 | 86,040 | 55 | 84,512 | 0.0650% |
| Test | Sep 5–8 | Sep 10 | 92 | 85,964 | 41 | 84,362 | 0.0486% |

- "Qualified in horizon" counts accounts with an Option-B `qualified_at` on
  the label day. Those without both directions in the observation window are
  unlabeled (8 / 54 / 51).
- Accounts with both directions in the window that appear in some laundering
  attempt but did not qualify on the label day are unlabeled
  (2,872 / 1,473 / 1,561).
- Shared account numbers: 8 account numbers occur at more than one bank
  (also visible in `HI-Small_accounts.csv`: 518,581 rows, 518,573 unique
  numbers). Labels are keyed by account number, so these would merge two real
  accounts. They are left unlabeled (none is in a laundering attempt; this
  removes 4 train label-0 accounts). Revisit if moving to LI-Small or larger
  variants, where a bank + account key may be needed.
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
| A. Keep as is | 83 / 395,647 | No |
| B. Shift train to Sep 2–5 → Sep 7 | 39 / 115,405* | Yes |
| C. Stack two train snapshots (1–4→6 and 2–5→7) | 122 rows (119 accounts) / 511,056* | Yes |
| D. Keep windows; in every snapshot, drop accounts (both classes) with no transactions in the last 3 days of the observation window | 77 / 265,866 | No |
| E. Ignore self-transfers, both as in/out evidence and when finding intermediaries (see below) | 45 / 141,321 | No |
| E + C. E with two stacked train snapshots | 85 rows (82 accounts) / 254,023 | Yes |

\* Counted before shared account numbers were excluded (may differ by a few
label-0 accounts).

Effect of D on every snapshot (last 3 days = Sep 2–4 / 4–6 / 6–8):

| Snapshot | Label 1 before → after | Label 0 before → after | Label 0 removed |
|---|---|---|---:|
| Train | 83 → 77 | 395,647 → 265,866 | 32.8% |
| Validation | 55 → 55 | 84,512 → 84,434 | 0.1% |
| Test | 41 → 41 | 84,362 → 84,275 | 0.1% |

The rule uses only transaction activity (no labels), is the same for both
classes and all snapshots, and barely changes validation/test.

Status: **E adopted 2026-10-06** as the default in `src/labels/snapshot.py`
and recorded in `docs/labeling_protocol.md` §3.1. Pending advisor
confirmation; reversible with `count_self_transfers=True`.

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
  nothing to predict from. D and E both remove it. (This is an extreme case;
  most positives lost under E have more activity, see the comparison below.)

#### Comparison: D versus E

| Snapshot | D: label 1 / 0 | E: label 1 / 0 |
|---|---|---|
| Train | 77 / 265,866 | 45 / 141,321 |
| Validation | 55 / 84,434 | 52 / 82,360 |
| Test | 41 / 84,275 | 41 / 82,216 |

- **E** fixes the root cause with one rule, and it also removes the Sep 1
  problem: adding D on top of E changes only about 1,000 label-0 accounts.
- E also ignores the 11 self-transfers inside laundering attempts when
  deciding who is an intermediary, since a self-transfer does not forward
  money. This changes one train positive (46 → 45). Attempt membership
  still uses the full attempts, so no attempt account becomes label 0.
- Cost of E: 32 fewer train positives than D. These accounts are real
  intermediaries in `Patterns.txt`, and most do have activity in the window
  (median ~7 transaction sides). Of the 37 lost versus the current rule, 33
  have no outbound transfer to another account in Sep 1–4 and 8 have no
  inbound transfer from another account (4 have neither). They become
  unlabeled, not label 0, because they fail the same in+out rule that label
  0 must pass. Relaxing the rule only for positives would reopen the
  shortcut the rule exists to prevent.
- **D** keeps more positives but adds a second rule and leaves the
  self-transfer gap in place.
- If train positives are too few under E, add a second train snapshot (E + C
  above: 85 positive rows). This needs a `configs/data.yml` change.
- Decision: E (more principled), adopted 2026-10-06, pending advisor
  confirmation.
- `src/labels/build_proxy.py` had the same gap. It was fixed on 2026-10-06
  with shared helpers (`without_self_transfers`,
  `attempts_without_self_transfers`), and the full-period EDA table was
  rebuilt: label 0 went from 399,454 to 164,923, and the 735 positives are
  unchanged.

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
examples). The label code is `src/labels/snapshot.py`. E is the default;
`count_self_transfers=True` gives the original rule, and
`recent_activity_days=3` gives D. The temporary test file that pinned these
counts was removed after the decision, as agreed. Team input needed on:

1. Advisor confirmation of E (asked 2026-10-07).
2. ~~Rebuild the full-period EDA label table with the same rule?~~ Done
   2026-10-06.
3. Is a second train snapshot (E + C, 85 positive rows) worth a config
   change?

## Reproducibility

Output MD5: `0561b3bfe1dc4ea73a4cfad713f90ccb` (2026-10-06, self-transfers
excluded). The earlier file (`cf15e844f1b294b2a6dc031f0675a4dd`) is
reproduced by adding `--count-self-transfers`.

Command:

```powershell
python -m src.labels.build_proxy `
  --transactions data/raw/HI-Small_Trans.csv `
  --patterns data/raw/HI-Small_Patterns.txt `
  --output data/processed/HI-Small_proxy_labels.csv
```

This is an account-level proxy label derived from synthetic laundering
patterns. It is not a confirmed money-mule determination.
