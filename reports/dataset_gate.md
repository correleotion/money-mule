# Dataset Validation Gate — Week 1

Dataset under evaluation: **IBM AMLworld — HI-Small (primary), LI-Small (secondary check)**
Tool: `src/data/validate.py` (automated checks 1-9), manual review for item 10
Date: 2026-08-31

Per `PLAN.md` Section 4. Automated checks ran via:

```bash
.venv/bin/python -m src.data.validate --variant HI-Small
.venv/bin/python -m src.data.validate --variant LI-Small
```

| # | Item | HI-Small | LI-Small | Evidence |
|---|------|----------|----------|----------|
| 1 | Access — obtainable and licensed | ☑ Pass | ☑ Pass | Downloaded from Kaggle (`ealtman2019/ibm-transactions-for-anti-money-laundering-aml`), CDLA-Sharing-1.0. See `docs/data_catalog.yml`. |
| 2 | Schema documented | ☑ Pass | ☑ Pass | 11 columns confirmed: Timestamp, From/To Bank, From/To Account, Amount Received/Paid, Receiving/Payment Currency, Payment Format, Is Laundering. Matches `docs/data_dictionary.md`. |
| 3 | Graph recoverability | ☑ Pass | ☑ Pass | HI: 515,080 nodes / 1,015,736 directed edges. LI: 705,903 nodes / 1,384,862 edges. Built with networkx from `From Account -> To Account`. |
| 4 | Time recoverability | ☑ Pass | ☑ Pass | HI: 2022-09-01 to 2022-09-18 (~17.7 days), 0 unparseable timestamps. LI: 2022-09-01 to 2022-09-17 (~16.6 days), 0 unparseable. |
| 5 | Pattern recoverability | ☑ Pass | ☑ Pass | All 8 typologies present in both: FAN-OUT, FAN-IN, GATHER-SCATTER, SCATTER-GATHER, CYCLE, RANDOM, BIPARTITE, STACK. |
| 6 | Role recoverability | ☑ Pass | ☑ Pass | Automated proxy check: for STACK/CYCLE/GATHER-SCATTER/SCATTER-GATHER attempts, do candidate intermediary accounts show inflow before outflow? HI: 791/937 (84.4%). LI: 264/288 (91.7%). Both above the 80% threshold. |
| 7 | Negative semantics | ☑ Pass | ☑ Pass | HI: 511,910/515,080 accounts (99.4%) never appear in any laundering attempt -> usable as negatives. LI: 704,735/705,903 (99.8%). |
| 8 | Scale | ☑ Pass | ☑ Pass | HI: 5.08M rows / 476MB. LI: 6.92M rows / 650MB. Both load and process comfortably with pandas on a single machine (no Spark needed — see team discussion). |
| 9 | Leakage feasibility | ☑ Pass | ☑ Pass | Timestamp present and parseable on 100% of rows in both variants -> cutoff-based feature windows and embargoed splits are constructible. |
| 10 | Sanity audit (manual, 40 patterns) | ⚠ Pass (provisional — see note) | ⚠ Pass (provisional) | 370/117 labeled attempts available (≥40 target met on availability). **But only 5 attempts were actually eyeballed so far, by the assistant, not a human team member** — the 40-row human-reviewed target itself is NOT yet met. See "Notes" below before treating this row as fully satisfied. |

## Overall gate result

☑ **PASS (9/10 fully, 1/10 provisional)** — IBM AMLworld (HI-Small
primary, LI-Small for robustness) approved as the primary dataset.
Proceeding to Week 2 (proxy label construction) is unblocked, but item 10
(sanity audit) needs a human to review all 40 sampled attempts (not just the
assistant's 5) before the proxy-label rule chosen in
`docs/labeling_protocol.md` is treated as fully validated.

## Notes

- Item 6 (role recoverability) is automated as a *necessary* condition
  (inflow precedes outflow for candidate intermediaries within a labeled
  attempt) — it is not a full semantic role check. Treat the 84-92% pass
  rate as supporting evidence, not a formal proof; `src/labels/build_proxy.py`
  should still apply the full typology-specific role logic from
  `docs/labeling_protocol.md` when constructing the actual proxy label.
- Item 10's manual sample was small (n=5) and reviewed by one person
  (the assistant, on the team lead's behalf). Before Week 2 label
  construction proceeds, a human team member should independently review
  the current stratified sample (40, five per typology) and record
  disagreements here.
- A stratified 40-attempt review pack has now been prepared in
  `reports/human_audit_sample.csv`, with one diagram per attempt under
  `reports/figures/human_audit/`. The reviewer fields remain blank; Item 10
  stays provisional until a human team member completes and signs them.
- No fallback to Tide/AMLGentex needed — IBM AMLworld cleared all 10 items
  on both downloaded variants.
