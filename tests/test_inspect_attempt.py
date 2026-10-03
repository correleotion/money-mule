"""Integration tests for the human-audit attempt inspector."""
from pathlib import Path

import pytest

from src.data.inspect_attempt import inspect_attempt
from src.data.parse_patterns import parse_patterns

PATTERNS_PATH = Path("data/raw/HI-Small_Patterns.txt")
AUDIT_CSV_PATH = Path("reports/human_audit_sample.csv")

pytestmark = pytest.mark.skipif(
    not PATTERNS_PATH.exists(),
    reason="HI-Small raw patterns are not available",
)


@pytest.fixture(scope="module")
def attempts():
    return parse_patterns(str(PATTERNS_PATH))


def test_stack_attempt_matches_the_prepared_audit(attempts):
    result = inspect_attempt(attempts, 239, AUDIT_CSV_PATH)

    assert result["matches_audit_csv"] is True
    assert len(result["computed_accounts"]) == 15
    assert result["positive_details"]["same_attempt"].all()


def test_excluded_bipartite_attempt_has_no_direct_positives(attempts):
    result = inspect_attempt(attempts, 22, AUDIT_CSV_PATH)

    assert result["matches_audit_csv"] is True
    assert result["computed_accounts"] == set()
    assert result["positive_details"].empty


def test_fan_in_evidence_can_point_to_another_attempt(attempts):
    result = inspect_attempt(attempts, 31, AUDIT_CSV_PATH)
    details = result["positive_details"].iloc[0]

    assert result["matches_audit_csv"] is True
    assert details["account_id"] == "812A09D40"
    assert details["outflow_attempt_id"] == 24
    assert bool(details["same_attempt"]) is False
