# Leakage Controls

See `PLAN.md` Section 8.

## Cutoff rule

Every feature for account `A` at prediction time `t` must satisfy:

```text
max(feature_transaction_time) <= t
```

Enforced/tested in `tests/test_feature_cutoffs.py`.

## Embargo / gap

The Week-2 baseline uses a four-day rolling observation window, a one-day
embargo, and a one-day future label horizon. The three frozen snapshot dates
are defined in `configs/data.yml`:

| Split | Observation window | Embargo | Label horizon |
|---|---|---|---|
| Train | Sep 1-4 | Sep 5 | Sep 6 |
| Validation | Sep 3-6 | Sep 7 | Sep 8 |
| Test | Sep 5-8 | Sep 9 | Sep 10 |

The full-period label table is for EDA only. Modeling labels must be derived
from `qualified_at` events inside the applicable future horizon. Test metrics
are evaluated once after model and operating K are frozen on validation.

Transactions after 2022-09-10 are excluded from model evaluation: EDA found
that ordinary background activity collapses after that date while synthetic
laundering transactions continue. Including the tail would let time/activity
artifacts reveal the label.

## Automated checks

- `tests/test_feature_cutoffs.py` — asserts no feature uses post-cutoff data.
- `tests/test_splits.py` — asserts temporal ordering of train/val/test and
  embargo gap.
- `tests/test_temporal_behavior.py` — observation bounds, strict earlier-inflow
  FIFO matching, no fund reuse, hidden-field independence and censoring at cutoff.
  Opening balance is unknown and set to zero for this proxy; future inflows or
  outflows are never used to complete a match.
- **Label-shuffle test**: shuffling labels must collapse PR-AUC to near
  chance level; run as part of the robustness suite (`src/evaluation/robustness.py`).

## Forbidden inputs

The following fields must never be predictive inputs:

- `Is Laundering` and any direct transformation of it.
- Laundering-attempt ID, typology, membership, role, or `qualified_at`.
- `proxy_intermediary_label`, `label_status`, `qualifying_attempt_count`, and
  `qualifying_typologies`.
- Future transactions or aggregates whose maximum timestamp exceeds the
  snapshot's observation end.
- Raw account/entity identifiers or names (`Account Number`, `Entity ID`,
  `Entity Name`) as model features. They may be join keys only.
- Any global network statistic computed on edges after the observation end.

Past laundering-derived neighborhood risk is allowed only when its source
labels would genuinely have been known before the observation end and its
lineage is recorded.
