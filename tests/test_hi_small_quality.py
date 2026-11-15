from datetime import datetime

from src.data.hi_small_quality import BANGKOK, RAW_HEADER, build_report


def test_report_counts_cells_once_across_chunks(tmp_path):
    source = tmp_path / "HI-Small_Trans.csv"
    valid = "2022/09/01 00:06,012,AB,013,BC,1.50,Euro,2.00,US Dollar,Wire,0"
    invalid = "bad-date,012,AB,013,BC,1.50,Euro,-2.00,,Wire,1"
    source.write_text("\n".join([",".join(RAW_HEADER), valid, invalid, invalid]), encoding="utf-8")

    tables = build_report(source, chunk_size=2, run_at=datetime(2026, 11, 15, tzinfo=BANGKOK))
    quality = tables["quality_summary"].set_index("status")
    assert quality["count"].to_dict() == {"passed": 27, "failed": 6, "skipped": 0}
    assert quality["values_checked"].unique().tolist() == [33]

    issues = tables["top_issues"].set_index("column")
    assert issues["failed_count"].to_dict() == {
        "Timestamp": 2, "Amount Paid": 2, "Payment Currency": 2,
    }
    assert issues["example_csv_line"].unique().tolist() == [3]
    assert issues["rule"].loc["Amount Paid"] == "parse_amount"

    steps = tables["execution_steps"].set_index(["column", "rule"])
    currency_step = steps.loc[("Payment Currency", "known_currency"), :]
    assert tuple(currency_step[["passed", "failed", "skipped"]]) == (1, 0, 2)
    assert currency_step["pass_rate_percent"] == 100
    assert (steps[["passed", "failed", "skipped"]].sum(axis=1) == 3).all()
