# Labeling Protocol — `proxy_intermediary_label`

Pre-registered target-construction rule. Must be finalized **before**
feature engineering begins, and not revised based on model performance
(to avoid circularity). See `PLAN.md` Section 5.

## 1. Typology definitions

Confirmed from `data/raw/*_Patterns.txt` (ground truth, 8 typologies match
the source paper exactly — see `docs/data_dictionary.md`):

- **Fan-out**: one account sends to many distinct downstream accounts in
  sequence. Source account is not an intermediary; downstream accounts are
  candidate intermediaries only if they also forward funds onward.
- **Fan-in**: many accounts send to one converging account.
- **Gather-scatter**: funds converge from many sources into one account,
  then fan out again shortly after — the converging/scattering account is
  the clearest intermediary role.
- **Scatter-gather**: funds fan out from one source to many accounts, then
  re-converge to a destination — the fan-out/fan-in accounts are candidate
  intermediaries.
- **Cycle**: funds move through a closed loop of accounts (observed up to
  ~10 hops in HI-Small); all non-origin accounts in the loop are candidate
  intermediaries.
- **Bipartite**: dense many-to-many transfers between two account groups.
- **Stack**: sequential chain of transfers, account A -> B -> C -> ... —
  every middle account is a role-clear intermediary by construction.
- **Random**: no strong structural pattern; treat cautiously as a source of
  proxy-positive labels (weakest structural signal of the 8).

Each pattern occurrence in the file is delimited by
`BEGIN LAUNDERING ATTEMPT - <TYPOLOGY>` / `END LAUNDERING ATTEMPT -
<TYPOLOGY>` and lists the exact transaction rows (in `Trans.csv` column
order) belonging to that laundering attempt, in temporal order.

## 2. Positive-label rule

TODO: exact rule (e.g. inflow -> outflow within delta_t, role-clarity
condition, temporal-ordering condition).

## 3. Negative-label rule

TODO: how non-intermediary / unknown accounts are defined (Section 4,
item 7 of the dataset gate).

## 4. Label-only vs. feature-pipeline separation

List every rule component here that also risks appearing as a predictive
feature, and the ablation (E5) used to test it:

| Label-rule component | Overlapping feature? | Tested via |
|-----------------------|------------------------|------------|
| | | E5 |

## 5. Sensitivity / robustness

Alternative label definition used for ablation E6: TODO.
