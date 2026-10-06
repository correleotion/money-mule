# EDA Decision Memo

One-page summary of decisions made during EDA (Week 1-2). See `PLAN.md`
Section 13.

## Data quality findings

- HI-Small contains 5,078,345 transactions and 515,080 accounts from
  2022-09-01 00:00 through 2022-09-18 16:18. All 11 raw columns have zero
  missing values and timestamps parse successfully.
- There are 5,177 laundering transactions in 370 labeled attempts covering
  all eight expected typologies.
- Option B yields 735 proxy-positive and 164,923 negative/unknown accounts;
  346,987 accounts lack both transaction directions with another account and
  2,435 laundering endpoints/non-intermediaries remain unlabeled. Prevalence
  among labeled accounts is 0.4437%. (Before the 2026-10-06 fix below:
  399,454 negative/unknown, 112,456 insufficiently observed, 0.1837%.)
- ~~Proxy-positive accounts are more active: median total transaction count is
  29 versus 11 for negative/unknown, and median summed unique in/out degree is
  7 versus 4.~~ **Superseded (2026-10-06):** that gap came from
  self-transfer-only negatives and mixed currencies. After the fixes below,
  the two groups look similar on basic activity: median total transactions
  29 (positive) vs 34 (negative/unknown), and median unique in/out degree 7
  vs 6.
- Background activity is not stationary. Daily volume is 208k-1.11M through
  Sep 10, then falls to 396 on Sep 11 and reaches 11 on Sep 18, while
  laundering transactions continue. Sep 11-18 is an unusable synthetic tail
  for ordinary temporal evaluation. The daily laundering-share metric
  (laundering transactions / all transactions per day) jumps from <1%
  before Sep 10 to 56-73% after — the source paper (Altman et al., NeurIPS
  2023, arXiv:2306.16424) notes that a lower laundering rate is more
  realistic and calls a comparable prior dataset with a 60% rate "a tiny,
  unrealistic scenario," and cites real bank data (Starnini et al.) with
  a laundering rate near 1 in 21,000 transactions — far lower than even
  this dataset's overall ~1-in-981 rate. A 56-73% daily share is therefore
  inconsistent with realistic laundering prevalence and corroborates,
  independently of the raw volume collapse, that this period should be
  excluded from evaluation.

## Key decisions

- Retain Option B as the pre-registered primary proxy definition. An account
  is positive if any attempt qualifies; BIPARTITE and RANDOM do not directly
  generate positives.
- Negative/unknown accounts must never appear in a laundering attempt and
  must have at least one inbound and one outbound transaction before cutoff.
- Keep laundering non-intermediaries and insufficiently observed accounts
  unlabeled rather than forcing them into the negative class.
- Use only data through Sep 10 for model evaluation. The baseline design uses
  four observation days, one embargo day, and a one-day future label horizon:
  train outcome Sep 6, validation outcome Sep 8, and test outcome Sep 10.
- Treat full-period labels as EDA/audit metadata only. Modeling labels will be
  constructed from timestamped `qualified_at` events in each future horizon.
- Forbid all direct ground-truth, attempt, typology, qualification, account-ID,
  and future-derived fields from predictive features.

## Resolved after EDA

- Human reviewer Phakpoom completed and signed the prepared 40-attempt
  HI-Small review (five attempts per typology) across 2026-09-27 and
  2026-09-28: 40 agreements, 0 disagreements, and 0 label corrections.

## Found after EDA (2026-10-06)

The Week-2 EDA did not check these. They were found while checking
per-snapshot label counts and defining transaction features, and the EDA
outputs were then regenerated (`src/data/run_eda.py`, `reports/figures/`).

1. **Self-transfers counted as inbound and outbound.**
   - 591,212 transactions (11.6%) have sender = receiver, mostly
     Reinvestment (481,056). All are within the same bank, and only 11 are
     laundering.
   - The in+out observability check counted one self-transfer as both
     directions. As a result, 234,531 accounts became negative/unknown
     without any transfer with another account.
   - Sep 1, the simulator's start-up day (1,114,921 transactions versus
     ~482k on weekdays), created ~130k such accounts in the train window.
   - Fix: self-transfers no longer count as in/out evidence or as
     forwarding (`docs/labeling_protocol.md` §3.1, decision 3). The 735
     positives are unchanged.
2. **Amounts mixed 15 currencies.**
   - Per-account totals and the amount distribution summed raw amounts, so
     1 Yen counted the same as 1 USD.
   - Fix: amounts are converted to USD with rates derived from
     cross-currency transactions (`src/data/currency.py`). The rates are
     constant across days.
   - Effect: median positive inbound total was 304,995 in mixed units and
     is 84,410 USD now; negative/unknown is 94,174 USD.
3. **Account numbers shared by banks.** 8 account numbers occur at more than
   one bank. Labels are keyed by account number, so these 8 are left
   unlabeled in snapshot labels.

**Consequence for modeling:** after the fixes, simple activity and amount
totals barely separate positives from negatives. This favors the planned
behavioral (pass-through timing) and network features over raw counts. It
also lowers the shortcut risk noted in the old finding above.

## Open questions carried into Week 3
- E6 is frozen as Option A (structural role in any typology) while retaining
  the primary negative/unknown eligibility rule. Option C is secondary only
  because it overlaps pass-through features.
- The temporal design has only one calendar day per validation/test horizon
  because HI-Small has a short usable background period. Robustness should
  repeat evaluation on LI-Small or a larger variant if compute permits.
- Repeated accounts across snapshots are allowed as time-indexed operational
  examples, but raw account IDs are forbidden. Past labels may be used only
  when they would have been known at that snapshot.
