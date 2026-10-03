"""Inspect one laundering attempt with the canonical Option-B evidence.

This human-audit helper calls ``src.labels.build_proxy.qualifying_events``,
the tested implementation of ``docs/labeling_protocol.md``. It deliberately
does not parse rules from Markdown, so its proposed positives stay identical
to the data used to color the human-audit diagrams.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.data.parse_patterns import LaunderingAttempt, parse_patterns
from src.labels.build_proxy import (
    CORE_INTERMEDIARY_TYPOLOGIES,
    ENDPOINT_TYPOLOGIES,
    EXCLUDED_TYPOLOGIES,
    qualifying_events,
)

DEFAULT_PATTERNS = Path("data/raw/HI-Small_Patterns.txt")
DEFAULT_AUDIT_CSV = Path("reports/human_audit_sample.csv")
DEFAULT_OUTPUT_DIR = Path("reports/human_audit_details")

TRANSACTION_COLUMNS = [
    "Timestamp",
    "From Account",
    "To Account",
    "Amount Paid",
    "Payment Currency",
    "Amount Received",
    "Receiving Currency",
]

DETAIL_COLUMNS = [
    "account_id",
    "received_from",
    "received_at",
    "amount_received",
    "receiving_currency",
    "forwarded_to",
    "qualified_at",
    "amount_paid",
    "payment_currency",
    "outflow_attempt_id",
    "outflow_typology",
    "same_attempt",
    "holding_hours",
]


def option_b_rule(typology: str) -> str:
    """Return the human-readable Option-B rule for one typology."""
    typology = typology.upper()
    if typology in CORE_INTERMEDIARY_TYPOLOGIES:
        return (
            "Middle accounts qualify when their first inbound transaction "
            "strictly precedes their first outbound transaction in this attempt."
        )
    if typology in ENDPOINT_TYPOLOGIES:
        return (
            "A recipient qualifies only when a strictly later laundering "
            "outflow is observed in this or another attempt."
        )
    if typology in EXCLUDED_TYPOLOGIES:
        return "This typology does not directly create Option-B positives."
    raise ValueError(f"Unsupported typology: {typology!r}")


def _first_account_row(
    frame: pd.DataFrame, account_column: str, account: str
) -> pd.Series | None:
    rows = frame.loc[frame[account_column].astype(str).eq(account)].sort_values(
        "Timestamp"
    )
    return None if rows.empty else rows.iloc[0]


def _matching_outflows(
    attempts: list[LaunderingAttempt], account: str, qualified_at: pd.Timestamp
) -> list[tuple[int, str, pd.Series]]:
    """Find the transaction row(s) supporting a qualification timestamp."""
    matches: list[tuple[int, str, pd.Series]] = []
    for attempt_id, attempt in enumerate(attempts):
        frame = attempt.transactions
        rows = frame.loc[
            frame["From Account"].astype(str).eq(account)
            & frame["Timestamp"].eq(qualified_at)
        ]
        for _, row in rows.iterrows():
            matches.append((attempt_id, attempt.typology, row))
    return matches


def positive_details(
    attempts: list[LaunderingAttempt], attempt_id: int
) -> pd.DataFrame:
    """Return evidence for accounts positive because of this attempt."""
    attempt = attempts[attempt_id]
    events = qualifying_events(attempts)
    selected = events.loc[events["attempt_id"].eq(attempt_id)].sort_values(
        "account_id"
    )
    rows: list[dict[str, object]] = []

    for event in selected.itertuples(index=False):
        account = str(event.account_id)
        received = _first_account_row(attempt.transactions, "To Account", account)
        if received is None:
            raise RuntimeError(
                f"Qualification for {account} has no inbound row in attempt {attempt_id}"
            )

        qualified_at = pd.Timestamp(event.qualified_at)
        outflows = _matching_outflows(attempts, account, qualified_at)
        if not outflows:
            raise RuntimeError(
                f"Qualification for {account} has no matching outflow at {qualified_at}"
            )

        # Prefer this attempt if the same account has duplicate timestamped
        # outflows elsewhere. Core typologies always qualify locally.
        outflows.sort(key=lambda item: (item[0] != attempt_id, item[0]))
        outflow_attempt_id, outflow_typology, forwarded = outflows[0]
        received_at = pd.Timestamp(received["Timestamp"])

        rows.append(
            {
                "account_id": account,
                "received_from": str(received["From Account"]),
                "received_at": received_at,
                "amount_received": received["Amount Received"],
                "receiving_currency": received["Receiving Currency"],
                "forwarded_to": str(forwarded["To Account"]),
                "qualified_at": qualified_at,
                "amount_paid": forwarded["Amount Paid"],
                "payment_currency": forwarded["Payment Currency"],
                "outflow_attempt_id": outflow_attempt_id,
                "outflow_typology": outflow_typology,
                "same_attempt": outflow_attempt_id == attempt_id,
                "holding_hours": round(
                    (qualified_at - received_at).total_seconds() / 3600, 2
                ),
            }
        )

    return pd.DataFrame.from_records(rows, columns=DETAIL_COLUMNS)


def account_assessment(
    attempts: list[LaunderingAttempt],
    attempt_id: int,
    positive_accounts: set[str] | None = None,
) -> pd.DataFrame:
    """Explain why every account in the attempt is or is not positive."""
    attempt = attempts[attempt_id]
    typology = attempt.typology.upper()
    frame = attempt.transactions
    positives = (
        set(positive_details(attempts, attempt_id)["account_id"])
        if positive_accounts is None
        else positive_accounts
    )
    rows: list[dict[str, object]] = []

    for account in sorted(attempt.accounts):
        first_in = _first_account_row(frame, "To Account", account)
        first_out = _first_account_row(frame, "From Account", account)

        if account in positives:
            reason = "Qualifies under the canonical Option-B rule."
        elif typology in EXCLUDED_TYPOLOGIES:
            reason = f"{typology} does not directly create Option-B positives."
        elif first_in is None:
            reason = "No inbound transaction in this attempt (source-only role)."
        elif typology in CORE_INTERMEDIARY_TYPOLOGIES and first_out is None:
            reason = "No outbound transaction in this attempt (destination-only role)."
        elif typology in CORE_INTERMEDIARY_TYPOLOGIES:
            reason = "First inbound does not strictly precede first outbound."
        else:
            reason = "No strictly later laundering outflow exists across all attempts."

        rows.append(
            {
                "account_id": account,
                "option_b_positive": "YES" if account in positives else "NO",
                "first_inbound_at": (
                    pd.NaT if first_in is None else first_in["Timestamp"]
                ),
                "first_outbound_in_attempt_at": (
                    pd.NaT if first_out is None else first_out["Timestamp"]
                ),
                "reason": reason,
            }
        )

    return pd.DataFrame(rows)


def audit_row(audit_csv: Path, attempt_id: int) -> pd.Series | None:
    """Load the prepared human-audit row for an attempt, when present."""
    if not audit_csv.exists():
        return None
    audit = pd.read_csv(audit_csv, dtype=str, keep_default_na=False)
    matches = audit.loc[audit["attempt_id"].astype(int).eq(attempt_id)]
    return None if matches.empty else matches.iloc[0]


def _pipe_accounts(value: str) -> set[str]:
    return {account for account in value.split("|") if account}


def inspect_attempt(
    attempts: list[LaunderingAttempt], attempt_id: int, audit_csv: Path
) -> dict[str, object]:
    """Build all console/CSV evidence for one attempt."""
    if attempt_id < 0 or attempt_id >= len(attempts):
        raise IndexError(
            f"attempt_id {attempt_id} is outside 0..{len(attempts) - 1}"
        )

    attempt = attempts[attempt_id]
    details = positive_details(attempts, attempt_id)
    computed_accounts = set(details["account_id"])
    prepared = audit_row(audit_csv, attempt_id)
    proposed_accounts = (
        None
        if prepared is None
        else _pipe_accounts(str(prepared["option_b_intermediary_accounts"]))
    )

    return {
        "attempt": attempt,
        "transactions": attempt.transactions[TRANSACTION_COLUMNS].sort_values(
            "Timestamp"
        ),
        "positive_details": details,
        "all_accounts": account_assessment(
            attempts, attempt_id, positive_accounts=computed_accounts
        ),
        "audit_row": prepared,
        "computed_accounts": computed_accounts,
        "proposed_accounts": proposed_accounts,
        "matches_audit_csv": (
            None if proposed_accounts is None else computed_accounts == proposed_accounts
        ),
    }


def _account_text(accounts: set[str] | None) -> str:
    if accounts is None:
        return "NOT AVAILABLE"
    return "|".join(sorted(accounts)) if accounts else "NONE"


def print_report(result: dict[str, object], attempt_id: int, show_all: bool) -> None:
    attempt = result["attempt"]
    assert isinstance(attempt, LaunderingAttempt)
    prepared = result["audit_row"]

    print(f"Attempt ID: {attempt_id}")
    print(f"Typology: {attempt.typology}")
    print(f"Parameters: {attempt.params or 'N/A'}")
    print(f"Transactions: {attempt.n_transactions}")
    print(f"Accounts: {len(attempt.accounts)}")
    print("Rule source: docs/labeling_protocol.md, Option B")
    print(f"Rule: {option_b_rule(attempt.typology)}")

    if prepared is not None:
        print(f"Audit sample number: {prepared['sample_number']}")
        print(f"Diagram: {prepared['diagram']}")
    print(f"Audit CSV proposed positives: {_account_text(result['proposed_accounts'])}")
    print(f"Recomputed Option-B positives: {_account_text(result['computed_accounts'])}")
    match = result["matches_audit_csv"]
    print(f"Matches audit CSV: {'N/A' if match is None else 'YES' if match else 'NO'}")

    print("\nTRANSACTIONS (chronological)")
    print(result["transactions"].to_string(index=False))

    print("\nOPTION-B POSITIVE EVIDENCE")
    details = result["positive_details"]
    if details.empty:
        print(f"NONE - {option_b_rule(attempt.typology)}")
    else:
        print(details.to_string(index=False))

    if show_all:
        print("\nALL ACCOUNT ASSESSMENTS")
        print(result["all_accounts"].to_string(index=False))


def save_csv_report(
    result: dict[str, object], attempt_id: int, output_dir: Path
) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    paths = [
        output_dir / f"attempt_{attempt_id}_transactions.csv",
        output_dir / f"attempt_{attempt_id}_positive_evidence.csv",
        output_dir / f"attempt_{attempt_id}_all_accounts.csv",
    ]
    result["transactions"].to_csv(paths[0], index=False)
    result["positive_details"].to_csv(paths[1], index=False)
    result["all_accounts"].to_csv(paths[2], index=False)
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Inspect one laundering attempt using the canonical Option-B rule"
    )
    parser.add_argument("attempt_id", type=int)
    parser.add_argument("--patterns", type=Path, default=DEFAULT_PATTERNS)
    parser.add_argument("--audit-csv", type=Path, default=DEFAULT_AUDIT_CSV)
    parser.add_argument("--show-all-accounts", action="store_true")
    parser.add_argument("--csv", action="store_true")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    args = parser.parse_args()

    attempts = parse_patterns(str(args.patterns))
    result = inspect_attempt(attempts, args.attempt_id, args.audit_csv)
    print_report(result, args.attempt_id, args.show_all_accounts)

    if args.csv:
        for path in save_csv_report(result, args.attempt_id, args.output_dir):
            print(f"Saved: {path}")


if __name__ == "__main__":
    main()
