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

## HI-Large: item 10 human audit (2026-10-25)

Scope: item 10 only. Automated items 1-9 were not run for HI-Large with
`src/data/validate.py`; source-level data checks for HI-Large are in
`reports/hi_large_august_validation.md`. This section does not claim a full
10/10 gate for HI-Large.

| # | Item | HI-Large | Evidence |
|---|------|----------|----------|
| 10 | Sanity audit (manual, 40 patterns) | ☑ Pass | Human reviewer Romnalin reviewed all 40 sampled HI-Large attempts (five per typology) on 2026-10-25: 40 agreements, 0 disagreements, and 0 label corrections. Signed checklist: `reports/hi_large_human_audit_sample.csv`. |

- Review pack: `data/processed/hi_large_experiment/hi_large_review_pack.zip`
  (`human_audit/`: 40 diagrams, `sample_transactions.csv`,
  `qualification_evidence.csv`, `qualification_outflow_transactions.csv`).
  Sampling matches Small: five attempts per typology at evenly spaced
  transaction-count positions, including the smallest and largest.
- The first seven columns of the signed checklist are byte-identical to the
  unsigned pack; only the five reviewer columns were filled.
- Observations recorded in the row notes, none of which changed an Option-B
  decision:
  - 10 of 40 attempts contain a single transaction (rows 1, 3, 6, 11, 16, 21,
    26, 29, 31, 36), so their typology shape is not visible. The same account
    pair appears in attempt 1599 (SCATTER-GATHER) and 13744 (RANDOM).
  - FAN-IN/FAN-OUT intermediaries can qualify through an outflow in another
    attempt; in rows 11 and 16 that outflow returns funds to the original
    sender. Option B does not restrict the recipient, so both were accepted.
  - Some accounts recur across attempts (e.g. 800ED43D0, 804682F80 and
    824BF4150 in attempts 3335, 6444, 6709, 6810 and 8970).
  - The three multi-transaction RANDOM attempts (rows 27, 28, 30) are linear
    forwarding chains; their 21 middle accounts are not positive from these
    attempts because Option B excludes RANDOM.
  - Amount outliers: row 24 (a 3,975,323,527.53 EUR outflow from 8003BFBB0)
    and row 34 (8047F0AB0 receives 83,202,529.38 USD). Possible simulator
    artefacts; they do not affect Option-B roles but may affect amount
    features.
- Option B does not test amounts or forwarding delay; several accepted
  intermediaries forward a different amount or after weeks (see notes).
