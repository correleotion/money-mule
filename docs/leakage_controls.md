# Leakage Controls

See `PLAN.md` Section 8.

## Cutoff rule

Every feature for account `A` at prediction time `t` must satisfy:

```text
max(feature_transaction_time) <= t
```

Enforced/tested in `tests/test_feature_cutoffs.py`.

## Embargo / gap

TODO: gap duration between train/validation/test partitions when
observation windows could overlap.

## Automated checks

- `tests/test_feature_cutoffs.py` — asserts no feature uses post-cutoff data.
- `tests/test_splits.py` — asserts temporal ordering of train/val/test and
  embargo gap.
- **Label-shuffle test**: shuffling labels must collapse PR-AUC to near
  chance level; run as part of the robustness suite (`src/evaluation/robustness.py`).

## Forbidden inputs

TODO: list any raw fields that must never be used as features (e.g. fields
only knowable post-hoc, or that directly encode the label rule — see
`docs/labeling_protocol.md` Section 4).
