# SMOTE level experiment (design, fixed before any result)

Written 2026-10-30 on branch exp/neighbor-features. Validation only; Small test not loaded.
Question: is the sparse-FP problem driven by the SMOTE multiplier (2,250/45 = x50)
rather than by the number of real positives? Motivated by Large Calendar, where the
better arm also had a lower multiplier (x2.7 vs x10.5); see reports/hi_large_calendar.md.

Arms (E3 67 inputs, RF 300/leaf5/sqrt, seeds 42/43/44, saved train-fitted inputs,
all else identical): SMOTE target positives 2,250 (reference, x50), 900 (x20),
450 (x10), 135 (x3). No other levels will be added after seeing results.

Criteria (same as before, reference = the 2,250 arm run in the same job):
sparse FP@100 below reference AND hits@100 >= 12 AND AP better in every seed
with the paired 500-draw bootstrap interval entirely above zero.
Also report AP, hits@25/50/100, total FP, sparse TP/FP and a monotone-trend read.
Lower sparse FP with the same hits is a composition shift, not a success claim.
Limits: validation reused many times; 3 sparse positives; exploratory.
