# EDA Decision Memo

One-page summary of decisions made during EDA (Week 1-2). See `PLAN.md`
Section 13.

## Data quality findings

- HI-Small contains 5,078,345 transactions and 515,080 accounts from
  2022-09-01 00:00 through 2022-09-18 16:18. All 11 raw columns have zero
  missing values and timestamps parse successfully.
- There are 5,177 laundering transactions in 370 labeled attempts covering
  all eight expected typologies.
- Option B yields 735 proxy-positive and 399,454 negative/unknown accounts;
  112,456 accounts lack both transaction directions and 2,435 laundering
  endpoints/non-intermediaries remain unlabeled. Prevalence among labeled
  accounts is 0.1837%.
- Proxy-positive accounts are more active: median total transaction count is
  29 versus 11 for negative/unknown, and median summed unique in/out degree is
  7 versus 4. These gaps are useful signals but also create shortcut risk.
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
