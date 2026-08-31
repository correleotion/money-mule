"""Run the Week 1 dataset validation gate (10-item checklist) against a
downloaded IBM AMLworld variant and print/report pass-fail evidence.

See PLAN.md Section 4 and reports/dataset_gate.md. Items 6 and 10
(role recoverability, sanity audit) are only partially automatable — this
script produces the evidence a human then reviews and signs off on.

Usage:
    .venv/bin/python -m src.data.validate --variant HI-Small
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import networkx as nx
import pandas as pd

from src.data.parse_patterns import TRANS_COLUMNS, parse_patterns, typology_counts

EXPECTED_TYPOLOGIES = {
    "FAN-OUT",
    "FAN-IN",
    "GATHER-SCATTER",
    "SCATTER-GATHER",
    "CYCLE",
    "RANDOM",
    "BIPARTITE",
    "STACK",
}


@dataclass
class CheckResult:
    item: int
    name: str
    passed: bool
    evidence: str


def load_trans(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = TRANS_COLUMNS  # source file has a duplicated "Account" header name
    df["Timestamp"] = pd.to_datetime(df["Timestamp"], format="%Y/%m/%d %H:%M")
    return df


def check_access(path: Path) -> CheckResult:
    ok = path.exists() and path.stat().st_size > 0
    return CheckResult(1, "Access", ok, f"{path} exists, {path.stat().st_size:,} bytes" if ok else f"{path} missing")


def check_schema(df: pd.DataFrame) -> CheckResult:
    ok = list(df.columns) == TRANS_COLUMNS
    return CheckResult(2, "Schema", ok, f"columns={list(df.columns)}")


def check_graph_recoverability(df: pd.DataFrame) -> tuple[CheckResult, nx.DiGraph]:
    g = nx.DiGraph()
    edges = df[["From Account", "To Account", "Amount Paid"]].itertuples(index=False, name=None)
    for src, dst, amount in edges:
        if g.has_edge(src, dst):
            g[src][dst]["weight"] += amount
            g[src][dst]["count"] += 1
        else:
            g.add_edge(src, dst, weight=amount, count=1)
    ok = g.number_of_nodes() > 0 and g.number_of_edges() > 0
    evidence = f"{g.number_of_nodes():,} nodes, {g.number_of_edges():,} directed edges"
    return CheckResult(3, "Graph recoverability", ok, evidence), g


def check_time_recoverability(df: pd.DataFrame) -> CheckResult:
    ts = df["Timestamp"]
    ok = ts.notna().all() and ts.is_monotonic_increasing is not None  # parses cleanly
    span = ts.max() - ts.min()
    evidence = f"range {ts.min()} to {ts.max()} ({span}); {ts.isna().sum()} unparseable timestamps"
    return CheckResult(4, "Time recoverability", ok and ts.isna().sum() == 0, evidence)


def check_pattern_recoverability(attempts) -> CheckResult:
    found = set(typology_counts(attempts).keys())
    ok = found == EXPECTED_TYPOLOGIES
    evidence = f"found {len(found)}/8 typologies: {sorted(found)}"
    return CheckResult(5, "Pattern recoverability", ok, evidence)


def check_role_recoverability(attempts) -> CheckResult:
    """Spot-check: in STACK/CYCLE attempts, every middle account should have
    both an inbound and an outbound edge within the attempt (temporal order:
    inbound before outbound) -- a necessary condition for being a role-clear
    intermediary. This is an automatable proxy for a human sanity check.
    """
    checked = 0
    role_clear = 0
    for a in attempts:
        if a.typology not in ("STACK", "CYCLE", "GATHER-SCATTER", "SCATTER-GATHER"):
            continue
        df = a.transactions.sort_values("Timestamp")
        in_time = {}
        out_time = {}
        for _, row in df.iterrows():
            in_time.setdefault(row["To Account"], row["Timestamp"])
            out_time.setdefault(row["From Account"], row["Timestamp"])
        middle_accounts = set(in_time) & set(out_time)
        for acct in middle_accounts:
            checked += 1
            if in_time[acct] <= out_time[acct]:
                role_clear += 1
    ok = checked > 0 and (role_clear / checked) > 0.8
    evidence = f"{role_clear}/{checked} candidate intermediary accounts show inflow-before-outflow ordering"
    return CheckResult(6, "Role recoverability", ok, evidence)


def check_negative_semantics(df: pd.DataFrame, attempts) -> CheckResult:
    laundering_accounts = set()
    for a in attempts:
        laundering_accounts.update(a.accounts)
    all_accounts = set(df["From Account"]) | set(df["To Account"])
    negatives = all_accounts - laundering_accounts
    ok = len(negatives) > 0
    evidence = f"{len(negatives):,} / {len(all_accounts):,} accounts never appear in a laundering attempt (candidate negatives)"
    return CheckResult(7, "Negative semantics", ok, evidence)


def check_scale(df: pd.DataFrame, path: Path) -> CheckResult:
    size_mb = path.stat().st_size / 1e6
    ok = size_mb < 2000  # workable on a single machine with pandas
    evidence = f"{len(df):,} rows, {size_mb:.0f} MB"
    return CheckResult(8, "Scale", ok, evidence)


def check_leakage_feasibility(df: pd.DataFrame) -> CheckResult:
    ok = df["Timestamp"].notna().all()
    evidence = "Timestamp present and parseable on all rows -> cutoff-based features are constructible"
    return CheckResult(9, "Leakage feasibility", ok, evidence)


def check_sanity_audit(attempts, sample_size: int = 20) -> CheckResult:
    ok = len(attempts) >= sample_size
    evidence = (
        f"{len(attempts)} labeled attempts available (>= {sample_size} required for manual review); "
        "manual review of the sample is NOT automated -- see reports/dataset_gate.md for sign-off"
    )
    return CheckResult(10, "Sanity audit (manual review required)", ok, evidence)


def run_gate(raw_dir: Path, variant: str) -> list[CheckResult]:
    trans_path = raw_dir / f"{variant}_Trans.csv"
    patterns_path = raw_dir / f"{variant}_Patterns.txt"

    results = [check_access(trans_path)]
    df = load_trans(trans_path)
    results.append(check_schema(df))
    graph_result, _graph = check_graph_recoverability(df)
    results.append(graph_result)
    results.append(check_time_recoverability(df))

    attempts = parse_patterns(str(patterns_path))
    results.append(check_pattern_recoverability(attempts))
    results.append(check_role_recoverability(attempts))
    results.append(check_negative_semantics(df, attempts))
    results.append(check_scale(df, trans_path))
    results.append(check_leakage_feasibility(df))
    results.append(check_sanity_audit(attempts))
    return results


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", default="HI-Small")
    parser.add_argument("--raw-dir", default="data/raw")
    args = parser.parse_args()

    results = run_gate(Path(args.raw_dir), args.variant)
    print(f"Dataset validation gate: {args.variant}\n")
    for r in results:
        status = "PASS" if r.passed else "FAIL"
        print(f"[{status}] {r.item:>2}. {r.name}\n        {r.evidence}\n")

    n_pass = sum(r.passed for r in results)
    print(f"{n_pass}/{len(results)} automated checks passed "
          f"(item 10 always needs a human sign-off regardless of this script's output).")


if __name__ == "__main__":
    main()
