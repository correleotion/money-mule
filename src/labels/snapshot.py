"""Build per-snapshot (modeling) proxy labels.

Rules are in ``docs/labeling_protocol.md`` Section 3.1 and the snapshot
windows in ``configs/data.yml``. For one snapshot:

- label 1: the account has an Option-B ``qualified_at`` event inside the
  label horizon and has at least one inbound and one outbound transaction
  inside the observation window.
- label 0: the account never appears in any laundering attempt and has at
  least one inbound and one outbound transaction inside the observation
  window.
- every other account is unlabeled and is left out of the result.

Two rules are still open (see ``reports/proxy_label_summary.md``, "Open
issue") and are therefore options. The defaults reproduce the documented
rule:

- ``count_self_transfers``: whether a transaction whose sender equals its
  receiver counts as inbound and outbound evidence.
- ``recent_activity_days``: when set, an account must also have at least one
  transaction in the last N days of the observation window (option D uses 3).
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping

import pandas as pd

from src.data.parse_patterns import LaunderingAttempt
from src.labels.build_proxy import _normalise_transactions, qualifying_events

SNAPSHOT_KEYS = {"observation_start", "observation_end", "label_start", "label_end"}


def _window(
    transactions: pd.DataFrame, start: str | pd.Timestamp, end: str | pd.Timestamp
) -> pd.DataFrame:
    return transactions.loc[
        transactions["Timestamp"].between(pd.Timestamp(start), pd.Timestamp(end))
    ]


def build_snapshot_labels(
    transactions: pd.DataFrame,
    events: pd.DataFrame,
    attempt_accounts: set[str],
    snapshot: Mapping[str, str],
    *,
    count_self_transfers: bool = True,
    recent_activity_days: int | None = None,
) -> pd.DataFrame:
    """Return ``account_id`` and ``label`` (1/0) for one snapshot.

    ``events`` is the output of ``qualifying_events``. ``attempt_accounts``
    holds every account that appears in any laundering attempt. Only
    transactions inside the observation window are used for eligibility.
    """
    missing = SNAPSHOT_KEYS - set(snapshot)
    if missing:
        raise ValueError(f"Missing snapshot keys: {sorted(missing)}")

    observed = _window(
        _normalise_transactions(transactions),
        snapshot["observation_start"],
        snapshot["observation_end"],
    )
    if not count_self_transfers:
        observed = observed.loc[observed["From Account"] != observed["To Account"]]

    eligible = set(observed["From Account"]) & set(observed["To Account"])

    if recent_activity_days is not None:
        recent_start = pd.Timestamp(snapshot["observation_end"]).normalize() - (
            pd.Timedelta(days=recent_activity_days - 1)
        )
        recent = observed.loc[observed["Timestamp"] >= recent_start]
        eligible &= set(recent["From Account"]) | set(recent["To Account"])

    qualified_at = pd.to_datetime(events["qualified_at"])
    in_horizon = qualified_at.between(
        pd.Timestamp(snapshot["label_start"]), pd.Timestamp(snapshot["label_end"])
    )
    qualified = set(events.loc[in_horizon, "account_id"])

    positives = qualified & eligible
    negatives = eligible - attempt_accounts
    # positives are attempt accounts, so the two classes cannot overlap
    assert not positives & negatives

    return pd.DataFrame(
        [(account, 1) for account in sorted(positives)]
        + [(account, 0) for account in sorted(negatives)],
        columns=["account_id", "label"],
    )


def build_all_snapshot_labels(
    transactions: pd.DataFrame,
    attempts: Iterable[LaunderingAttempt],
    snapshots: Mapping[str, Mapping[str, str]],
    **options,
) -> dict[str, pd.DataFrame]:
    """Build labels for every snapshot in ``snapshots`` (e.g. train/validation/test).

    ``options`` are passed to ``build_snapshot_labels``.
    """
    attempts = list(attempts)
    events = qualifying_events(attempts)
    attempt_accounts = {account for attempt in attempts for account in attempt.accounts}
    return {
        name: build_snapshot_labels(
            transactions, events, attempt_accounts, snapshot, **options
        )
        for name, snapshot in snapshots.items()
    }
