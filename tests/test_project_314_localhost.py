import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "build_project_314_localhost", ROOT / "scripts" / "build_project_314_localhost.py"
)
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def test_dashboard_dataset_matches_notebook_report():
    dataset = builder.build_dataset()

    assert dataset["source_notebook"] == "12_hi_small_quality_report.ipynb"
    assert dataset["full_cell_audit"] is True
    assert dataset["rows"] == 5_078_345
    assert dataset["target_columns"] == 11
    assert dataset["total_cells"] == 55_861_795
    assert dataset["dirty_cells"] == 0
    assert len(dataset["config"]) == 11


def test_refresh_replaces_only_the_embedded_payload(tmp_path):
    html = tmp_path / "index.html"
    html.write_text("before<script>window.MULE_REPORT={};</script><script>after", encoding="utf-8")

    builder.refresh_html(html)

    updated = html.read_text(encoding="utf-8")
    assert updated.startswith("before<script>window.MULE_REPORT=")
    assert '"source_notebook":"12_hi_small_quality_report.ipynb"' in updated
    assert updated.endswith("</script><script>after")
