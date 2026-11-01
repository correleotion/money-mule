# Time-respecting 2-hop features (design, fixed before any result)

2026-10-30, branch exp/neighbor-features. Validation only; Small test not loaded.
Why this and not more data: Small has no earlier snapshot without look-ahead (data
starts Sep 1; train label Sep 6 is the latest day not after validation's Sep 6
cutoff), and a longer window or Large reruns are infeasible on this machine
(13 GiB disk free, 16 GB RAM).

Observation-window ledger only, self-transfers removed, no labels/Patterns/typology/
post-cutoff data. Edges carry first and last transaction time; a path u->r->x is
time-respecting if last(r->x) >= first(u->r) (ties count). Counts are distinct accounts,
shown as log1p; no path gives 0 (a true zero, not missing).

| Column | Definition |
|---|---|
| `two_hop_out_reach` | distinct x != v with a time-respecting v->r->x path |
| `two_hop_in_reach` | distinct w != v with a time-respecting w->s->v path |
| `timed_reciprocal_partners` | distinct r with v->r then r->v, time-respecting |
`timed_reciprocal_partners` resembles the CYCLE definition (label-adjacent), so arms:
`hop3` = E3 + all three (70 inputs); `hop2` = E3 + the first two (69). Reference = E3
(reproduces AP 0.0973 / sparse FP 56). RF 300/leaf5/sqrt, SMOTE 2,250, seeds 42/43/44,
train-only median/scaling. Same criteria as before: sparse FP@100 < reference AND
hits@100 >= 12 AND AP better in every seed with paired 500-draw interval above zero;
also report total FP and sparse TP. Lower sparse FP at equal hits is a composition
shift only. Limits: validation reused, 3 sparse positives, exploratory.
