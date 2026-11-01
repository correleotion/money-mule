"""Compare two feature CSVs from different machines without relying on byte-level MD5.

Reports shape, column names/order, ID sets, NaN patterns and the largest numeric
difference per column. Read-only; never rewrites either file.

Run: python -m src.evaluation.compare_feature_csv A.csv B.csv [--atol 1e-9 --rtol 1e-9]
Exit code 0 = equivalent within tolerance, 1 = different.
"""
import argparse
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd


def _md5(path):
    digest = hashlib.md5()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def compare(a: pd.DataFrame, b: pd.DataFrame, id_col="account_id", atol=1e-9, rtol=1e-9):
    """Return (equivalent, problems, per-column table). Rows are aligned by id_col."""
    problems = []
    if list(a.columns) != list(b.columns):
        only_a, only_b = set(a.columns) - set(b.columns), set(b.columns) - set(a.columns)
        problems.append(f"columns differ (only in A: {sorted(only_a)}, only in B: {sorted(only_b)}"
                        f"{'' if only_a or only_b else ', same names in a different order'})")
    if len(a) != len(b):
        problems.append(f"row counts differ: {len(a)} vs {len(b)}")
    for name, frame in (("A", a), ("B", b)):
        if id_col in frame and frame[id_col].duplicated().any():
            problems.append(f"{name} has duplicate {id_col}")
    if id_col in a and id_col in b:
        ids_a, ids_b = set(a[id_col]), set(b[id_col])
        if ids_a != ids_b:
            problems.append(f"{id_col} sets differ: {len(ids_a - ids_b)} only in A, {len(ids_b - ids_a)} only in B")
    if problems:
        return False, problems, pd.DataFrame()
    a, b = a.set_index(id_col).sort_index(), b.set_index(id_col).sort_index()
    rows = []
    for column in [c for c in a.columns if c in b.columns]:
        x, y = a[column], b[column]
        numeric = pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y)
        nan_same = bool((x.isna() == y.isna()).all())
        if numeric:
            xv, yv = x.to_numpy(dtype=float), y.to_numpy(dtype=float)
            both = ~(np.isnan(xv) | np.isnan(yv))
            diff = np.abs(xv[both] - yv[both])
            max_abs = float(diff.max()) if diff.size else 0.0
            max_rel = float((diff / np.maximum(np.abs(xv[both]), 1e-300)).max()) if diff.size else 0.0
            ok = nan_same and bool(np.allclose(xv[both], yv[both], rtol=rtol, atol=atol))
        else:
            max_abs = max_rel = float("nan")
            ok = nan_same and bool((x.fillna("") == y.fillna("")).all())
        rows.append({"column": column, "numeric": numeric, "nan_pattern_same": nan_same,
                     "max_abs_diff": max_abs, "max_rel_diff": max_rel, "within_tolerance": ok})
    table = pd.DataFrame(rows)
    bad = table.loc[~table.within_tolerance, "column"].tolist()
    if bad:
        problems.append(f"{len(bad)} column(s) outside tolerance: {bad[:10]}{'...' if len(bad) > 10 else ''}")
    return not problems, problems, table


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("file_a")
    p.add_argument("file_b")
    p.add_argument("--id-col", default="account_id")
    p.add_argument("--atol", type=float, default=1e-9)
    p.add_argument("--rtol", type=float, default=1e-9)
    args = p.parse_args()
    a = pd.read_csv(args.file_a, dtype={args.id_col: str})
    b = pd.read_csv(args.file_b, dtype={args.id_col: str})
    for name, path, frame in (("A", args.file_a, a), ("B", args.file_b, b)):
        print(f"{name}: {path}  bytes={Path(path).stat().st_size:,}  rows={len(frame):,}  "
              f"cols={frame.shape[1]}  md5={_md5(path)}")
    equivalent, problems, table = compare(a, b, args.id_col, args.atol, args.rtol)
    if len(table):
        worst = table.sort_values("max_abs_diff", ascending=False).head(5)
        print(f"\nLargest differences (atol={args.atol:g}, rtol={args.rtol:g}):")
        print(worst.to_string(index=False))
        print(f"\nexact-identical columns: {int((table.max_abs_diff == 0).sum())} of {len(table)}")
    print("\nRESULT:", "EQUIVALENT within tolerance" if equivalent else "DIFFERENT")
    for problem in problems:
        print(" -", problem)
    raise SystemExit(0 if equivalent else 1)


if __name__ == "__main__":
    main()
