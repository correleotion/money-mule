"""Parse IBM AMLworld *_Patterns.txt into structured laundering-attempt records.

Each attempt block in the source file looks like:

    BEGIN LAUNDERING ATTEMPT - FAN-OUT:  Max 16-degree Fan-Out
    2022/09/01 00:06,021174,800737690,012,80011F990,2848.96,Euro,...,ACH,1
    ...
    END LAUNDERING ATTEMPT - FAN-OUT

This is the primary input to proxy-label construction (src/labels/build_proxy.py)
and to the Week 1 dataset validation gate (src/data/validate.py).
See docs/labeling_protocol.md and docs/data_dictionary.md.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

TRANS_COLUMNS = [
    "Timestamp",
    "From Bank",
    "From Account",
    "To Bank",
    "To Account",
    "Amount Received",
    "Receiving Currency",
    "Amount Paid",
    "Payment Currency",
    "Payment Format",
    "Is Laundering",
]


@dataclass
class LaunderingAttempt:
    """One BEGIN/END block: a single laundering attempt of a given typology."""

    typology: str
    params: str
    transactions: pd.DataFrame = field(repr=False)

    @property
    def accounts(self) -> list[str]:
        """Ordered, de-duplicated list of accounts touched by this attempt."""
        seen: list[str] = []
        for col in ("From Account", "To Account"):
            for acct in self.transactions[col]:
                if acct not in seen:
                    seen.append(acct)
        return seen

    @property
    def n_transactions(self) -> int:
        return len(self.transactions)


def parse_patterns(path: str) -> list[LaunderingAttempt]:
    """Parse a *_Patterns.txt file into a list of LaunderingAttempt records."""
    attempts: list[LaunderingAttempt] = []
    current_typology: str | None = None
    current_params: str = ""
    current_rows: list[list[str]] = []

    with open(path, encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line:
                continue

            if line.startswith("BEGIN LAUNDERING ATTEMPT"):
                header = line.split(" - ", 1)[1]
                if ":" in header:
                    typology, params = header.split(":", 1)
                else:
                    typology, params = header, ""
                current_typology = typology.strip()
                current_params = params.strip()
                current_rows = []
                continue

            if line.startswith("END LAUNDERING ATTEMPT"):
                if current_typology is not None:
                    df = pd.DataFrame(current_rows, columns=TRANS_COLUMNS)
                    numeric_cols = ["Amount Received", "Amount Paid", "Is Laundering"]
                    for col in numeric_cols:
                        df[col] = pd.to_numeric(df[col])
                    df["Timestamp"] = pd.to_datetime(df["Timestamp"], format="%Y/%m/%d %H:%M")
                    attempts.append(
                        LaunderingAttempt(
                            typology=current_typology,
                            params=current_params,
                            transactions=df,
                        )
                    )
                current_typology = None
                current_rows = []
                continue

            if current_typology is not None:
                current_rows.append(line.split(","))

    return attempts


def typology_counts(attempts: list[LaunderingAttempt]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for a in attempts:
        counts[a.typology] = counts.get(a.typology, 0) + 1
    return counts


if __name__ == "__main__":
    import sys

    attempts = parse_patterns(sys.argv[1] if len(sys.argv) > 1 else "data/raw/HI-Small_Patterns.txt")
    print(f"Parsed {len(attempts)} laundering attempts")
    for typology, count in sorted(typology_counts(attempts).items(), key=lambda kv: -kv[1]):
        print(f"  {typology:16s} {count}")
