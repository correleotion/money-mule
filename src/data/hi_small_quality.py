"""Build the HI-Small transaction quality tables consumed by dashboards."""

from __future__ import annotations

import argparse
import csv
from collections import Counter
from datetime import datetime, timedelta, timezone
from math import isfinite
from pathlib import Path
from tempfile import TemporaryDirectory

import pandas as pd

from src.data.parse_patterns import TRANS_COLUMNS
from src.features.transaction import FORMATS


CURRENCIES = frozenset({
    "Australian Dollar", "Bitcoin", "Brazil Real", "Canadian Dollar", "Euro",
    "Mexican Peso", "Ruble", "Rupee", "Saudi Riyal", "Shekel", "Swiss Franc",
    "UK Pound", "US Dollar", "Yen", "Yuan",
})
STATUSES = ("passed", "failed", "skipped")
BANGKOK = timezone(timedelta(hours=7))
RAW_HEADER = tuple("Account" if column.endswith(" Account") else column for column in TRANS_COLUMNS)


def validator(func):
    func._role = "validator"
    return func


def transformer(func):
    func._role = "transformer"
    return func


@validator
def must_exist(value):
    if pd.isna(value) or str(value).strip().lower() in {"", "n/a", "null", "none", "nan"}:
        raise ValueError("Missing value")
    return value


@transformer
def parse_timestamp(value):
    try:
        return datetime.strptime(value.strip(), "%Y/%m/%d %H:%M")
    except ValueError as error:
        raise ValueError("Expected timestamp in YYYY/MM/DD HH:MM format") from error


@transformer
def parse_amount(value):
    try:
        amount = float(value)
    except ValueError as error:
        raise ValueError("Amount is not numeric") from error
    if not isfinite(amount):
        raise ValueError("Amount must be finite")
    if amount < 0:
        raise ValueError("Amount must be non-negative")
    return amount


@validator
def known_currency(value):
    if value not in CURRENCIES:
        raise ValueError("Currency is outside the HI-Small reference list")
    return value


@validator
def known_payment_format(value):
    if value not in FORMATS:
        raise ValueError("Payment format is outside the HI-Small reference list")
    return value


@validator
def binary_label(value):
    if value not in {"0", "1"}:
        raise ValueError("Expected 0 or 1")
    return value


RULES = {
    "Timestamp": (must_exist, parse_timestamp),
    "From Bank": (must_exist,),
    "From Account": (must_exist,),
    "To Bank": (must_exist,),
    "To Account": (must_exist,),
    "Amount Received": (must_exist, parse_amount),
    "Receiving Currency": (must_exist, known_currency),
    "Amount Paid": (must_exist, parse_amount),
    "Payment Currency": (must_exist, known_currency),
    "Payment Format": (must_exist, known_payment_format),
    "Is Laundering": (must_exist, binary_label),
}


# Adapted from Monad and SquishyEngine v1.0, linked in the handoff README.
class Monad:
    def __init__(self, value, row, col):
        self.value = value
        self.input_row = row
        self.output_column = col
        self.status = "pending"   # 'pending' -> 'valid' -> 'success' (or 'dirty')
        self.final_value = None
        self.stopped = False
        self.step = 0
        self.logs = []

    def _log(self, func_name, role_type, status, details=None):
        self.logs.append({
            "row": self.input_row,
            "col": self.output_column,
            "step": self.step,
            "role_type": role_type,
            "role": func_name,
            "status": status,
            "value": str(self.value),
            "details": details,
        })

    def __or__(self, func):
        """Overloads the `|` operator so we can write: monad | func"""
        self.step += 1
        role = getattr(func, "_role", "validator")
        name = func.__name__

        # 1. If the chain already finished or failed, mark remaining steps 'skipped'
        if self.stopped:
            self._log(name, role, "skipped")
            return self

        # 2. Otherwise, run the function inside a try/except safety net
        try:
            result = func(self.value)
            if role == "validator":
                self.value = result
                self.status = "valid"
                self._log(name, role, "passed")
            elif role == "transformer":
                self.value = result
                self.final_value = result
                self.status = "success"
                self.stopped = True  # First working parser wins! Stop trying others.
                self._log(name, role, "passed")

        except Exception as err:
            if role == "validator":
                self.status = "dirty"
                self.final_value = None
                self.stopped = True  # Failed security check! Stop immediately.
                self._log(name, role, "failed", str(err))
            elif role == "transformer":
                # Parser didn't fit—log failure, keep self.stopped = False to try the next one!
                self._log(name, role, "failed", str(err))

        return self

    def apply(self, pipeline):
        """Runs a list of functions and checks if all transformers failed."""
        has_transformer = False
        for func in pipeline:
            if getattr(func, "_role", "validator") == "transformer":
                has_transformer = True
            self | func  # Calls self.__or__(func)

        # What if 'NotDate' passed must_exist ('valid'), then failed EVERY date parser?
        if self.status in ["pending", "valid"]:
            if has_transformer:
                self.status = "dirty"
                self.final_value = None
                self.step += 1
                self._log("chain_exhausted", "system", "failed", "All transformers failed")
            else:
                # Pipeline only had validators, and all of them passed!
                self.status = "success"
                self.final_value = self.value

        return self


def build_report(source: Path, chunk_size: int, run_at: datetime) -> dict[str, pd.DataFrame]:
    """Summarize row counts, step counts and terminal failures for one CSV run."""
    with source.open(encoding="utf-8-sig", newline="") as handle:
        if tuple(next(csv.reader(handle), ())) != RAW_HEADER:
            raise ValueError("Unexpected HI-Small transaction header")

    totals = Counter()
    steps = Counter()
    issues = Counter()
    examples = {}
    rows_checked = 0

    # With pure, single-column rules, repeated values have identical outcomes.
    # Run the Monad once per distinct value in each chunk and weight by row count.
    chunks = pd.read_csv(
        source, header=0, names=TRANS_COLUMNS, dtype=str,
        keep_default_na=False, chunksize=chunk_size,
    )
    for chunk in chunks:
        chunk.index = pd.RangeIndex(rows_checked + 2, rows_checked + len(chunk) + 2)
        rows_checked += len(chunk)
        for column, pipeline in RULES.items():
            grouped = chunk[column].reset_index(name="value").groupby("value", sort=False)
            groups = grouped["index"].agg(["size", "first"])
            for value, count, first_row in groups.itertuples():
                result = Monad(value, row=first_row, col=column).apply(pipeline)
                status = "passed" if result.status == "success" else "failed"
                totals[status] += count
                for entry in result.logs:
                    if entry["role_type"] != "system":
                        steps[column, entry["step"], entry["role"], entry["status"]] += count

                if status == "failed":
                    failure = next(
                        entry for entry in reversed(result.logs)
                        if entry["status"] == "failed" and entry["role_type"] != "system"
                    )
                    issue = column, failure["role"], failure["details"]
                    issues[issue] += count
                    examples.setdefault(issue, first_row)
        print(f"Checked {rows_checked:,} transaction records", flush=True)

    if not rows_checked:
        raise ValueError("No transactions to report")

    values_checked = rows_checked * len(RULES)
    quality = pd.DataFrame([
        {
            "status": status,
            "count": totals[status],
            "percent": 100 * totals[status] / values_checked,
            "rows_checked": rows_checked,
            "columns_checked": len(RULES),
            "values_checked": values_checked,
            "dataset": "HI-Small",
            "source_file": source.name,
        }
        for status in STATUSES
    ])
    top_issues = pd.DataFrame([
        (column, rule, reason, count, examples[column, rule, reason])
        for (column, rule, reason), count in issues.most_common()
    ], columns=["column", "rule", "reason", "failed_count", "example_csv_line"]).astype({
        "column": "string", "rule": "string", "reason": "string",
        "failed_count": "int64", "example_csv_line": "int64",
    })
    execution = []
    for column, pipeline in RULES.items():
        for step, func in enumerate(pipeline, 1):
            counts = {status: steps[column, step, func.__name__, status] for status in STATUSES}
            attempted = counts["passed"] + counts["failed"]
            execution.append({
                "column": column, "step": step, "rule": func.__name__, **counts,
                "pass_rate_percent": 100 * counts["passed"] / attempted if attempted else None,
            })

    tables = {
        "quality_summary": quality,
        "top_issues": top_issues,
        "execution_steps": pd.DataFrame(execution),
    }
    for table in tables.values():
        table.insert(0, "run_date", pd.Series(run_at.date().isoformat(), index=table.index, dtype="string"))
        table.insert(0, "run_id", pd.Series(run_at.isoformat(timespec="microseconds"), index=table.index, dtype="string"))
    return tables


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("data/raw/HI-Small_Trans.csv"))
    parser.add_argument("--output", type=Path, required=True, help="New directory for one report run")
    parser.add_argument("--chunk-size", type=int, default=250_000)
    parser.add_argument("--expected-rows", type=int, default=5_078_345)
    args = parser.parse_args()
    if args.chunk_size <= 0 or args.expected_rows <= 0:
        parser.error("--chunk-size and --expected-rows must be positive")
    if args.output.exists():
        parser.error("--output must designate a new report directory")

    tables = build_report(args.source, args.chunk_size, datetime.now(BANGKOK))
    actual_rows = int(tables["quality_summary"]["rows_checked"].iloc[0])
    if actual_rows != args.expected_rows:
        raise ValueError(f"Expected {args.expected_rows:,} rows, got {actual_rows:,}")

    # Stage all files together; readers only see the new directory after writing succeeds.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=args.output.parent) as temporary:
        stage = Path(temporary) / "report"
        stage.mkdir()
        for name, table in tables.items():
            table.to_parquet(stage / f"{name}.parquet", index=False)
        stage.rename(args.output)
    print(f"Report written to {args.output}")


if __name__ == "__main__":
    main()
