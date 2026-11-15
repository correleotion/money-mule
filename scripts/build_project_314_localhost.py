"""Refresh the Project 314 static dashboard from the HI-Small notebook tables."""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data.hi_small_quality import RULES  # noqa: E402


REPORT_DIR = ROOT / "hi_small_quality"
HTML_PATH = ROOT / "project-314-small-localhost" / "index.html"
PAYLOAD_PATTERN = re.compile(r"window\.MULE_REPORT=(.*?);</script><script>", re.DOTALL)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def build_dataset(report_dir: Path = REPORT_DIR) -> dict:
    quality = pd.read_parquet(report_dir / "quality_summary.parquet")
    issues = pd.read_parquet(report_dir / "top_issues.parquet")
    execution = pd.read_parquet(report_dir / "execution_steps.parquet")
    run_ids = set(quality["run_id"]) | set(issues["run_id"]) | set(execution["run_id"])
    if len(run_ids) != 1:
        raise ValueError("Project 314 requires one matching run across all three report tables")

    rows = int(quality["rows_checked"].iloc[0])
    if quality["values_checked"].nunique() != 1 or int(quality["values_checked"].iloc[0]) != rows * len(RULES):
        raise ValueError("HI-Small report dimensions do not match the notebook rule set")

    failed_by_column = issues.groupby("column")["failed_count"].sum().to_dict()
    columns = [
        {"col": column, "success": rows - int(failed_by_column.get(column, 0)),
         "dirty": int(failed_by_column.get(column, 0))}
        for column in RULES
    ]
    steps = []
    for row in execution.itertuples(index=False):
        for status in ("passed", "failed", "skipped"):
            count = int(getattr(row, status))
            if count:
                steps.append({"col": row.column, "step": int(row.step), "role": row.rule,
                              "status": status, "count": count})

    issue_rows = [
        {"col": row.column, "raw": f"CSV line {int(row.example_csv_line)}", "count": int(row.failed_count),
         "details": row.reason, "example_rows": [int(row.example_csv_line)]}
        for row in issues.itertuples(index=False)
    ]
    passed = int(quality.loc[quality["status"].eq("passed"), "count"].sum())
    failed = int(quality.loc[quality["status"].eq("failed"), "count"].sum())
    run_id = next(iter(run_ids))
    config = [
        {"source": column, "target": column,
         "type": "datetime" if column == "Timestamp" else "float" if column.startswith("Amount ") else "string",
         "rules": [rule.__name__ for rule in pipeline]}
        for column, pipeline in RULES.items()
    ]
    return {
        "id": "actual",
        "title": "HI-Small · full-file quality audit",
        "is_fixture": False,
        "full_cell_audit": True,
        "source_notebook": "12_hi_small_quality_report.ipynb",
        "rows": rows,
        "raw_columns": len(RULES),
        "target_columns": len(RULES),
        "batch_size": rows,
        "generated_at": run_id,
        "scope": "Full-file schema and value validation using the same RULES loaded by 12_hi_small_quality_report.ipynb",
        "engine": "Monad + SquishyEngine (HI-Small notebook rules)",
        "config": config,
        "batches": [{
            "batch": 1,
            "label": "Full file",
            "source_date": str(quality["run_date"].iloc[0]),
            "rows": rows,
            "success_rows": rows if not failed else 0,
            "critical_success_rows": rows if not failed else 0,
            "self_transfers": 0,
            "column_counts": columns,
            "steps": steps,
            "issues": issue_rows,
            "traces": [],
            "preview": [],
        }],
        "lineage": ["HI-Small_Trans.csv", "11 notebook RULES", "chunked full-file audit",
                    "quality Parquet tables", "Project 314 dashboard"],
        "success_rows": rows if not failed else 0,
        "critical_success_rows": rows if not failed else 0,
        "self_transfers": 0,
        "total_cells": passed + failed,
        "passed_cells": passed,
        "dirty_cells": failed,
        "run_date": str(quality["run_date"].iloc[0]),
        "report_command": "python -m src.data.hi_small_quality --output data/interim/hi_small_quality/run-01",
        "files": {path.name: _sha256(path) for path in sorted(report_dir.glob("*.parquet"))},
    }


def refresh_html(html_path: Path = HTML_PATH, report_dir: Path = REPORT_DIR) -> None:
    html = html_path.read_text(encoding="utf-8")
    payload = {"schema_version": 1, "datasets": [build_dataset(report_dir)]}
    replacement = "window.MULE_REPORT=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";</script><script>"
    updated, count = PAYLOAD_PATTERN.subn(lambda _: replacement, html, count=1)
    if count != 1:
        raise ValueError("Could not locate the embedded Project 314 report")
    html_path.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    refresh_html()
    print(f"Updated {HTML_PATH.relative_to(ROOT)} from {REPORT_DIR.relative_to(ROOT)}")
