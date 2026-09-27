"""Tests for src/data/validate.py and src/data/parse_patterns.py.

Uses the real HI-Small files in data/raw/ (gitignored) — skipped if not
present, e.g. on a machine that hasn't run the download step yet.
"""
from pathlib import Path

import pytest

from src.data.parse_patterns import parse_patterns
from src.data.run_eda import _review_sample
from src.data.validate import EXPECTED_TYPOLOGIES, load_trans, run_gate

RAW_DIR = Path("data/raw")
HI_TRANS = RAW_DIR / "HI-Small_Trans.csv"
HI_PATTERNS = RAW_DIR / "HI-Small_Patterns.txt"

requires_data = pytest.mark.skipif(
    not HI_TRANS.exists() or not HI_PATTERNS.exists(),
    reason="HI-Small dataset not present in data/raw/ (see README.md Quickstart)",
)


@requires_data
def test_parse_patterns_finds_all_typologies():
    attempts = parse_patterns(str(HI_PATTERNS))
    found = {a.typology for a in attempts}
    assert found == EXPECTED_TYPOLOGIES


@requires_data
def test_parse_patterns_transactions_are_all_laundering():
    attempts = parse_patterns(str(HI_PATTERNS))
    for a in attempts:
        assert (a.transactions["Is Laundering"] == 1).all()


@requires_data
def test_load_trans_schema():
    df = load_trans(HI_TRANS)
    assert "Is Laundering" in df.columns
    assert df["Timestamp"].notna().all()


@requires_data
def test_gate_all_automated_checks_pass_on_hi_small():
    results = run_gate(RAW_DIR, "HI-Small")
    failed = [r for r in results if not r.passed]
    assert not failed, f"Failed checks: {[(r.item, r.name, r.evidence) for r in failed]}"


@requires_data
def test_human_audit_sample_has_five_unique_attempts_per_typology():
    attempts = parse_patterns(str(HI_PATTERNS))
    sample = _review_sample(attempts)

    assert len(sample) == 40
    attempt_ids = [attempt_id for attempt_id, _attempt in sample]
    assert len(set(attempt_ids)) == 40

    typology_counts = {}
    for _attempt_id, attempt in sample:
        typology_counts[attempt.typology] = typology_counts.get(attempt.typology, 0) + 1
    assert typology_counts == {typology: 5 for typology in EXPECTED_TYPOLOGIES}
