"""Local dashboards must distinguish missing score files from unfinished runs."""
from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_calendar_summary_available_without_local_scores():
    script = Path(__file__).resolve().parents[1] / 'app/large_dashboard.py'
    app = AppTest.from_file(script, default_timeout=60).run()
    assert not app.exception
    assert app.metric[0].value == '372,099'
    assert app.metric[2].value == '34'
    assert not any('is running' in item.value for item in app.info)
    if not Path('data/processed/hi_large_calendar/validation_scores.npz').exists():
        assert any('ยังไม่มีไฟล์คะแนนรายบัญชี' in item.value for item in app.info)
