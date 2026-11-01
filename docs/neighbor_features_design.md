# One-hop neighbor features (design, fixed before any result)

Status: DESIGN ONLY. Not implemented, not run. Written 2026-10-30.
Goal: give sparse accounts (<= 3 external window transactions) evidence from
their counterparties, to separate sparse positives from sparse normal accounts.
Not a guaranteed fix; three earlier representation changes failed
(class weight 5 partial, 11-column mask worse, gap shrink worse; see
`reports/rf_sparse_features.md`, `reports/rf_sparse_gap` outputs).

## Scope and leakage rules
- Observation window only; reuse `build_account_graph` (bank/account-keyed,
  self-transfers removed, frozen train FX). No raw timestamps beyond the window.
- Neighbor values come only from neighbors' own observation-window ledger
  activity. Forbidden: any label, Patterns, typology, attempt membership,
  `Is Laundering`, proxy status, post-cutoff transactions.
- Neighbors may be unlabeled/unscored accounts; they stay in the graph.

## Five candidate columns (fixed; no tuning, no extra columns later)
| Column | Definition | Missing when |
|---|---|---|
| `recipient_forward_share` | share of out-neighbors with >= 1 outbound edge to an account other than v | no out-neighbor |
| `sender_relay_share` | share of in-neighbors with >= 1 inbound edge from an account other than v | no in-neighbor |
| `nbr_mean_log_degree_out` | mean log1p(unique_all_counterparties) of out-neighbors | no out-neighbor |
| `nbr_mean_log_degree_in` | mean log1p(unique_all_counterparties) of in-neighbors | no in-neighbor |
| `nbr_sparse_share` | share of all neighbors with <= 3 external window transactions | no neighbor |

Missing values use the existing train-only median imputation. No indicator
columns (SMOTE would interpolate them; see item 45).
`recipient_forward_share` resembles the STACK/CYCLE simulator definition, so it
is label-adjacent: report the arm with and without it (E5-style).

## Arms (validation only, same RF 300/leaf5/sqrt, SMOTE 2,250, seeds 42/43/44)
1. `original` E3 67 inputs (reference, must reproduce AP 0.0973, hits 12,
   sparse FP 56, sparse TP 3 on the local files).
2. `nbr5` = E3 + all five columns (72 inputs).
3. `nbr4` = E3 + the four columns without `recipient_forward_share` (71).
Primary: `nbr5` vs `original`; `nbr4` is the leakage-adjacency check.

## Success criteria (same gates as `assess_candidate`)
- sparse false positives at K=100 below the reproduced reference (56) and
  hits@100 >= 12;
- paired class-stratified 500-draw bootstrap AP difference interval entirely
  above zero AND AP improves in every seed;
- also report: AP, hits@25/50/100, total FP, sparse TP (keep 3/3), ranks of
  the three sparse positives (8027EC510, 811BD8570, 801DAF060) and of the
  three reference FP (805D13150, 809EC36F0, 80FDBF100).
- Lower sparse FP with hits unchanged is a composition shift, not a success
  claim. Fewer than 4 sparse positives cannot support a subgroup-recall claim.

## Tests required before running
- no post-cutoff data and no labels reach the features (hidden-label
  independence, as in `tests/test_temporal_behavior`);
- one-to-one join by (bank, account); no duplicate IDs;
- hand-checked toy graph for each column; self-transfers excluded;
- preprocessing fit on train only.

## Limits
- Validation was already used many times; any gain is exploratory and needs a
  new time period to confirm. Small Test is used and must not be re-scored.
- One-hop only; 2-hop / time-respecting paths remain future work.
- Neighbor degree is aggregated over the window, not time-ordered.
