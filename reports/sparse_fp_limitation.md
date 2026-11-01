# Sparse-account false positives: experiments and limitation (HI-Small validation)

**Status: CLOSED (2026-10-30), documented as a limitation, following the teammate's original reports**
(`reports/rf_sparse_balance.md`, `reports/rf_sparse_features.md`). **Official reference baseline = the
teammate's controlled runs: AP 0.0965, hits@100 12, sparse FP 57.**

Branch `exp/neighbor-features`, 2026-10-30. Seven supplementary experiments; none met all pre-registered criteria. Validation only; the used Small test
was not loaded or re-scored. All arms: RF 300 trees / leaf 5 / sqrt, SMOTE 2,250
(except where noted), seeds 42/43/44, 82,412 validation accounts, 52 positives.
Sparse = at most 3 external window transactions. Criteria were fixed before each
run: sparse FP@100 below the reference, hits@100 >= 12, and AP better in every
seed with a paired 500-draw bootstrap interval entirely above zero.

## Problem
Normal (proxy label 0) accounts with 2-3 window transactions occupy ranks 1-3
and most of the early false positives (16 of 17 in the Top 25, 56 of 88 in the
Top 100 on the local files). Real sparse positives exist (3 in validation,
e.g. 8027EC510, a STACK intermediary) and are all found in the Top 100, so
sparse accounts cannot simply be dropped.

## What was tried
| Experiment | AP | Hits@100 | Sparse FP@100 | Verdict |
|---|---:|---:|---:|---|
| Reference E3 RF + SMOTE (local) | 0.0973 | 12 | 56 | baseline |
| Class weight 5 instead of SMOTE (`rf_sparse_balance.md`) | 0.0964 | 12 | 50 | partial; AP interval crosses 0 |
| Mask 11 share/rate/gap columns (`rf_sparse_features.md`) | 0.0397 | 11 | 79 | worse, rejected |
| Mask + indicator | 0.0419 | 10 | 81 | worse, rejected |
| Shrink 3 gap columns toward train prior, k=5 (`configs/rf_sparse_gap.yml`) | 0.0654 | 12 | 73 | worse, rejected |
| + 5 one-hop neighbor features (`nbr5`) | 0.1069 | 12 | 62 | not passed |
| + 4 neighbor features without `recipient_forward_share` (`nbr4`) | 0.1093 | 12 | 54 | not passed |
| SMOTE target 900 / 450 / 135 (x20 / x10 / x3), `rf_smote_level` | 0.1039 / 0.1102 / 0.1195 | 12 | 64 / 63 / 66 | not passed; sparse FP rose as the multiplier fell |
| LightGBM binary, class weight 50 (`rf_ranking`) | 0.0872 | 10 | 37 | not passed; hits fell |
| LightGBM lambdarank, truncation 100 (`rf_ranking`) | 0.0894 | 11 | 44 | not passed; hits fell |
| + 2 time-respecting 2-hop columns (`hop2`, `rf_two_hop`) | 0.0906 | 12 | 63 | not passed |
| + 3 columns incl. `timed_reciprocal_partners` (`hop3`) | 0.1367 | 12 | 64 | AP gate met (+0.0394 [+0.0037, +0.0746], all seeds) but sparse FP rose; see below |

Reference rows for the first three come from the teammate's controlled runs (AP 0.0965,
sparse FP 57), which are the official reference. All other rows were run on this Mac's Oct 12 feature
files (MD5 differ from the reference files) and are compared with that local reproduction (0.0973 / 56).
They are supplementary: read each against its own baseline and do not mix the two baselines or restate
local deltas against 57.

Neighbor features: AP difference vs reference nbr5 +0.0096 [-0.0156, +0.0406],
nbr4 +0.0120 [-0.0114, +0.0420]; AP did not improve in every seed (seed 43 lower
in both). The three reference false positives (805D13150, 809EC36F0, 80FDBF100)
stay at ranks 1-7 in every arm.

SMOTE level: no interval excludes zero (135: +0.022 [-0.013, +0.063]); this does
not support the multiplier (x50) as the main cause, although Large Calendar's better
arm also had a lower multiplier (x2.7 vs x10.5), so that confound is not the whole story.

### The one AP signal (hop3) is narrow and label-adjacent
Post-hoc check, evaluation only (Patterns used to describe results, never as features;
typology inferred from label-day transactions, memberships overlap, small groups):
- Top 100 holds the same 12 positives under `original` and `hop3`; AP and Hits@25
  (8 -> 10) rose because already-found positives moved up (e.g. median rank 7 -> 2.5).
- `timed_reciprocal_partners` > 0 for 8 of 52 positives (15.4%) vs 0.8% of negatives;
  all 8 are overlapping-typology or BIPARTITE accounts already inside the Top 100.
- The 40 missed positives (STACK 23, pure CYCLE 15 incl. one with the feature > 0) do not
  move (STACK median rank 28,048 -> 32,247). `hop2` without the reciprocal column does
  not help, so the signal is that one CYCLE-like column.
Do not report it as a new capability; if mentioned, report with and without it (E5 style).

## Interpretation (hypotheses, not causal proof)
- In the observation window a sparse positive and a sparse normal account look
  alike: quiet, then money arrives late. The positive forwards on the label day,
  after the cutoff, which the model must not see.
- Re-representing the same window (masking, shrinking) or adding one-hop
  neighbor context did not separate them on 52 validation positives; intervals
  are wide and validation has been reused many times, so small gains are not
  distinguishable from noise.
- The training set has only 7 sparse positives out of 45, so the model also has
  little real evidence for this subgroup.

## Decision
Documented as a limitation rather than fixed. The system ranks accounts for
human review; it does not claim that a high score means a mule. Not done and
not claimed: longer observation windows and additional historical snapshots. Small
has no earlier snapshot without look-ahead (data starts Sep 1; train label Sep 6 is the
latest day not after validation's cutoff), and Large reruns are infeasible on the
current machine (13 GiB disk free, 16 GB RAM). Large Calendar is supporting evidence
only: four train snapshots lowered sparse FP@100 from 32 to 12 and raised hits 27 -> 34,
but total FP fell only 73 -> 66 (a composition shift) and training population,
multiplier and calendar coverage changed together. Any confirmation needs a new,
pre-registered time period.

## Reproduce
```
python -m src.models.rf_sparse_features --config configs/rf_sparse_gap.yml --output-dir data/processed/rf_sparse_gap
python -m src.models.rf_neighbor      # data/processed/rf_neighbor
python -m src.models.rf_smote_level   # data/processed/rf_smote_level
python -m src.models.rf_ranking       # data/processed/rf_ranking
python -m src.models.rf_two_hop       # data/processed/rf_two_hop
```
Designs and criteria (fixed before results): `docs/neighbor_features_design.md`,
`docs/smote_level_design.md`, `docs/ranking_objective_design.md`,
`docs/two_hop_design.md`. Tests: `tests/test_neighbor_features.py`,
`tests/test_rf_ranking.py`, `tests/test_two_hop.py`.
