"""Construct account-level proxy intermediary labels from laundering attempts.

The pre-registered primary definition is Option B in
``docs/labeling_protocol.md``. An account is positive when it occupies a
qualifying intermediary role in at least one attempt. Accounts are eligible
as negative/unknown only when they never occur in any laundering attempt and
have at least one inbound and one outbound transaction before the prediction
cutoff.

The function deliberately returns excluded accounts with a missing label so
that laundering endpoints and poorly observed accounts cannot silently enter
the negative class.

Self-transfers (sender = receiver) do not count as inbound or outbound
evidence and are ignored when finding intermediaries, because they do not
move money between accounts (``docs/labeling_protocol.md`` §3.1, decision 3).
``count_self_transfers=True`` restores the earlier behaviour.
"""
from __future__ import annotations

import argparse
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path

import pandas as pd

from src.data.parse_patterns import TRANS_COLUMNS, LaunderingAttempt, parse_patterns

CORE_INTERMEDIARY_TYPOLOGIES = {
    "STACK",
    "CYCLE",
    "GATHER-SCATTER",
    "SCATTER-GATHER",
}
ENDPOINT_TYPOLOGIES = {"FAN-OUT", "FAN-IN"}
EXCLUDED_TYPOLOGIES = {"BIPARTITE", "RANDOM"}
REQUIRED_TRANSACTION_COLUMNS = {"Timestamp", "From Account", "To Account"}


def _normalise_transactions(transactions: pd.DataFrame) -> pd.DataFrame:
    missing = REQUIRED_TRANSACTION_COLUMNS - set(transactions.columns)
    if missing:
        raise ValueError(f"Missing transaction columns: {sorted(missing)}")

    result = transactions.copy()
    result["Timestamp"] = pd.to_datetime(result["Timestamp"])
    if result["Timestamp"].isna().any():
        raise ValueError("Timestamp contains missing or unparseable values")
    return result


def without_self_transfers(transactions: pd.DataFrame) -> pd.DataFrame:
    """Drop transactions whose sender equals their receiver."""
    return transactions.loc[transactions["From Account"] != transactions["To Account"]]


def attempts_without_self_transfers(
    attempts: Iterable[LaunderingAttempt],
) -> list[LaunderingAttempt]:
    """Copy attempts with self-transfers removed (for finding intermediaries)."""
    return [
        replace(attempt, transactions=without_self_transfers(attempt.transactions))
        for attempt in attempts
    ]


def _before_cutoff(
    transactions: pd.DataFrame, cutoff: str | pd.Timestamp | None
) -> pd.DataFrame:
    if cutoff is None:
        return transactions
    return transactions.loc[transactions["Timestamp"] <= pd.Timestamp(cutoff)]


def _attempt_transactions(
    attempt: LaunderingAttempt, cutoff: str | pd.Timestamp | None
) -> pd.DataFrame:
    return _before_cutoff(_normalise_transactions(attempt.transactions), cutoff)


def _first_times(
    transactions: pd.DataFrame, account_column: str
) -> dict[str, pd.Timestamp]:
    if transactions.empty:
        return {}
    return transactions.groupby(account_column)["Timestamp"].min().to_dict()


def _qualifying_accounts(
    attempts: list[LaunderingAttempt], cutoff: str | pd.Timestamp | None
) -> tuple[dict[str, set[int]], dict[str, set[str]]]:
    """Return qualifying attempt IDs and typologies for each positive account."""
    events = qualifying_events(attempts, cutoff)
    qualifying_attempts: dict[str, set[int]] = defaultdict(set)
    qualifying_typologies: dict[str, set[str]] = defaultdict(set)
    for event in events.itertuples(index=False):
        qualifying_attempts[event.account_id].add(event.attempt_id)
        qualifying_typologies[event.account_id].add(event.typology)
    return qualifying_attempts, qualifying_typologies


def qualifying_events(
    attempts: Iterable[LaunderingAttempt],
    cutoff: str | pd.Timestamp | None = None,
    rule: str = "B",
) -> pd.DataFrame:
    """Return the timestamped qualification events (Option B by default).

    ``rule="A"`` is the pre-registered E6 alternative: within any typology
    (including RANDOM and BIPARTITE) an account qualifies when its first
    inbound strictly precedes its first outbound in the same attempt.

    ``qualified_at`` is the first observed outflow that completes the
    intermediary role for the relevant attempt. This timestamp supports
    future label-horizon construction without exposing label metadata as a
    predictive feature.
    """
    if rule not in {"A", "B"}:
        raise ValueError(f"Unknown positive rule: {rule!r}")
    attempts = list(attempts)
    attempt_frames = [_attempt_transactions(attempt, cutoff) for attempt in attempts]
    nonempty = [frame for frame in attempt_frames if not frame.empty]
    suspicious = (
        pd.concat(nonempty, ignore_index=True)
        if nonempty
        else pd.DataFrame(columns=sorted(REQUIRED_TRANSACTION_COLUMNS))
    )
    global_out_times = {
        account: sorted(group["Timestamp"].tolist())
        for account, group in suspicious.groupby("From Account")
    }
    records: list[dict[str, object]] = []

    for attempt_id, (attempt, frame) in enumerate(zip(attempts, attempt_frames)):
        typology = attempt.typology.upper()
        if frame.empty or (rule == "B" and typology in EXCLUDED_TYPOLOGIES):
            continue

        local_first_in = _first_times(frame, "To Account")
        local_first_out = _first_times(frame, "From Account")

        if rule == "A" or typology in CORE_INTERMEDIARY_TYPOLOGIES:
            candidates = {
                account: local_first_out[account]
                for account in local_first_in.keys() & local_first_out.keys()
                if local_first_in[account] < local_first_out[account]
            }
        elif typology in ENDPOINT_TYPOLOGIES:
            # A FAN-OUT recipient or FAN-IN sink becomes an intermediary only
            # when a later laundering outflow is observed, including in a
            # different attempt. The strict inequality enforces ordering.
            candidates = {}
            for account, received_at in local_first_in.items():
                out_times = global_out_times.get(account, [])
                later_index = bisect_right(out_times, received_at)
                if later_index < len(out_times):
                    candidates[account] = out_times[later_index]
        else:
            raise ValueError(f"Unsupported typology: {attempt.typology!r}")

        records.extend(
            {
                "account_id": account,
                "attempt_id": attempt_id,
                "typology": typology,
                "qualified_at": qualified_at,
            }
            for account, qualified_at in candidates.items()
        )

    return pd.DataFrame.from_records(
        records,
        columns=["account_id", "attempt_id", "typology", "qualified_at"],
    )


def build_proxy_labels(
    transactions: pd.DataFrame,
    attempts: Iterable[LaunderingAttempt],
    cutoff: str | pd.Timestamp | None = None,
    count_self_transfers: bool = False,
) -> pd.DataFrame:
    """Build auditable labels for every account in ``transactions``.

    ``proxy_intermediary_label`` is 1 for Option-B positives, 0 for eligible
    negative/unknown accounts, and ``pd.NA`` for accounts excluded from model
    training. Features and eligibility counts use only transactions at or
    before ``cutoff``. Appearance in any laundering attempt is checked over
    the complete supplied attempt list so a known laundering endpoint is never
    mislabeled as a negative.
    """
    attempts = list(attempts)
    observed = _before_cutoff(_normalise_transactions(transactions), cutoff)
    # Every account stays in the table, including accounts whose only
    # transactions are self-transfers (they become insufficiently observed).
    transaction_accounts = set(observed["From Account"]) | set(observed["To Account"])
    role_attempts = attempts
    if not count_self_transfers:
        observed = without_self_transfers(observed)
        role_attempts = attempts_without_self_transfers(attempts)
    qualifying_attempts, qualifying_typologies = _qualifying_accounts(
        role_attempts, cutoff
    )

    inbound_count = observed.groupby("To Account").size().to_dict()
    outbound_count = observed.groupby("From Account").size().to_dict()
    laundering_accounts = {
        account for attempt in attempts for account in attempt.accounts
    }
    all_accounts = transaction_accounts | laundering_accounts

    records: list[dict[str, object]] = []
    for account in sorted(all_accounts):
        is_positive = account in qualifying_attempts
        is_observable = (
            inbound_count.get(account, 0) >= 1
            and outbound_count.get(account, 0) >= 1
        )

        if is_positive:
            label = 1
            status = "positive"
        elif account in laundering_accounts:
            label = pd.NA
            status = "excluded_laundering_non_intermediary"
        elif is_observable:
            label = 0
            status = "negative_unknown"
        else:
            label = pd.NA
            status = "excluded_insufficient_observability"

        records.append(
            {
                "account_id": account,
                "proxy_intermediary_label": label,
                "label_status": status,
                "inbound_txn_count": inbound_count.get(account, 0),
                "outbound_txn_count": outbound_count.get(account, 0),
                "qualifying_attempt_count": len(
                    qualifying_attempts.get(account, set())
                ),
                "qualifying_typologies": "|".join(
                    sorted(qualifying_typologies.get(account, set()))
                ),
            }
        )

    result = pd.DataFrame.from_records(records)
    result["proxy_intermediary_label"] = result[
        "proxy_intermediary_label"
    ].astype("Int64")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Option-B proxy labels")
    parser.add_argument("--transactions", required=True, type=Path)
    parser.add_argument("--patterns", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cutoff", help="Inclusive prediction cutoff timestamp")
    parser.add_argument(
        "--count-self-transfers",
        action="store_true",
        help="Earlier rule: count a self-transfer as inbound and outbound",
    )
    args = parser.parse_args()

    ledger = pd.read_csv(args.transactions)
    if len(ledger.columns) != len(TRANS_COLUMNS):
        raise ValueError(
            f"Expected {len(TRANS_COLUMNS)} transaction columns, "
            f"found {len(ledger.columns)}"
        )
    ledger.columns = TRANS_COLUMNS
    labels = build_proxy_labels(
        ledger,
        parse_patterns(str(args.patterns)),
        cutoff=args.cutoff,
        count_self_transfers=args.count_self_transfers,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    labels.to_csv(args.output, index=False)


if __name__ == "__main__":
    main()
