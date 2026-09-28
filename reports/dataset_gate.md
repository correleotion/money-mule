# Dataset Validation Gate — Week 1

Dataset under evaluation: **IBM AMLworld — HI-Small (primary), LI-Small (secondary check)**
Tool: `src/data/validate.py` (automated checks 1-9), manual review for item 10
Date: 2026-08-31
Human-audit sign-off completed: **2026-09-28**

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
| 10 | Sanity audit (manual, 40 patterns) | ☑ Pass | ⚠ Not independently audited | Human reviewer Phakpoom reviewed all 40 sampled HI-Small attempts (five per typology) on 2026-09-27 to 2026-09-28: 40 agreements, 0 disagreements, and 0 label corrections. LI-Small has sufficient labeled attempts but was not included in this manual review pack. |

## Overall gate result

☑ **PASS — HI-Small 10/10 fully satisfied.** IBM AMLworld HI-Small is
approved as the primary dataset. LI-Small passed automated items 1-9 and
remains the secondary robustness dataset; its manual sanity audit was not
part of the current 40-attempt sign-off.

## Notes

- Item 6 (role recoverability) is automated as a *necessary* condition
  (inflow precedes outflow for candidate intermediaries within a labeled
  attempt) — it is not a full semantic role check. Treat the 84-92% pass
  rate as supporting evidence, not a formal proof; `src/labels/build_proxy.py`
  should still apply the full typology-specific role logic from
  `docs/labeling_protocol.md` when constructing the actual proxy label.
- Human reviewer Phakpoom completed the stratified HI-Small review pack in
  `reports/human_audit_sample.csv` across 2026-09-27 and 2026-09-28. All 40
  sampled attempts (five per typology) agreed with the proposed Option-B
  intermediary labels; there were 0 disagreements and 0 corrections.
- The signed review used the corresponding diagrams under
  `reports/figures/human_audit/` together with transaction-level evidence.
  Item 10 is therefore complete for the primary HI-Small dataset.
- No fallback to Tide/AMLGentex is needed. LI-Small remains available for
  secondary robustness checks, with a separate human audit required only if
  the project promotes it to a separately validated modeling dataset.
