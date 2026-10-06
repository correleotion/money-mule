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
  receiver counts as inbound and outbound evidence. When False, such
  transactions are also ignored when deciding who is an Option-B
  intermediary, because a self-transfer does not forward money.
- ``recent_activity_days``: when set, an account must also have at least one
  transaction in the last N days of the observation window (option D uses 3).

Accounts are keyed by account number alone. A few account numbers occur at
more than one bank (8 in HI-Small), which merges different real accounts, so
``build_all_snapshot_labels`` leaves those numbers unlabeled.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace

import pandas as pd

from src.data.parse_patterns import LaunderingAttempt
from src.labels.build_proxy import _normalise_transactions, qualifying_events

SNAPSHOT_KEYS = {"observation_start", "observation_end", "label_start", "label_end"}
BANK_COLUMNS = {"From Bank", "To Bank"}


def ambiguous_account_numbers(transactions: pd.DataFrame) -> set[str]:
    """Return account numbers that appear with more than one bank."""
    missing = BANK_COLUMNS - set(transactions.columns)
    if missing:
        raise ValueError(f"Missing transaction columns: {sorted(missing)}")
    pairs = pd.concat(
        [
            transactions[["From Bank", "From Account"]].set_axis(["bank", "account"], axis=1),
            transactions[["To Bank", "To Account"]].set_axis(["bank", "account"], axis=1),
        ]
    ).drop_duplicates()
    banks_per_account = pairs.groupby("account")["bank"].nunique()
    return set(banks_per_account.index[banks_per_account > 1])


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
    excluded_accounts: Iterable[str] = (),
) -> pd.DataFrame:
    """Return ``account_id`` and ``label`` (1/0) for one snapshot.

    ``events`` is the output of ``qualifying_events``. ``attempt_accounts``
    holds every account that appears in any laundering attempt. Only
    transactions inside the observation window are used for eligibility.
    ``excluded_accounts`` are always left unlabeled.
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
    eligible -= set(excluded_accounts)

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

    ``transactions`` must include ``From Bank`` and ``To Bank`` so that
    account numbers shared by several banks can be left unlabeled.
    ``options`` are passed to ``build_snapshot_labels``.
    """
    ambiguous = ambiguous_account_numbers(transactions)
    attempts = list(attempts)
    # Attempt membership always uses the full attempts, so an account that
    # appears in an attempt only through a self-transfer never becomes label 0.
    attempt_accounts = {account for attempt in attempts for account in attempt.accounts}

    if options.get("count_self_transfers", True):
        events = qualifying_events(attempts)
    else:
        events = qualifying_events(
            replace(
                attempt,
                transactions=attempt.transactions.loc[
                    attempt.transactions["From Account"]
                    != attempt.transactions["To Account"]
                ],
            )
            for attempt in attempts
        )
    return {
        name: build_snapshot_labels(
            transactions,
            events,
            attempt_accounts,
            snapshot,
            excluded_accounts=ambiguous,
            **options,
        )
        for name, snapshot in snapshots.items()
    }
