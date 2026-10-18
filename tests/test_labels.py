"""Integration tests for the pre-registered Option-B proxy label.

Tests should skip cleanly when those gitignored files are unavailable.
"""
from pathlib import Path

import pandas as pd
import pytest

from src.data.parse_patterns import parse_patterns
from src.labels.build_proxy import build_proxy_labels

PATTERNS_PATH = Path("data/raw/HI-Small_Patterns.txt")
PROCESSED_LABELS_PATH = Path("data/processed/HI-Small_proxy_labels.csv")

pytestmark = pytest.mark.skipif(
    not PATTERNS_PATH.exists(),
    reason="HI-Small raw patterns are not available",
)


@pytest.fixture(scope="module")
def real_pattern_labels() -> pd.DataFrame:
    attempts = parse_patterns(str(PATTERNS_PATH))
    laundering_transactions = pd.concat(
        [attempt.transactions for attempt in attempts], ignore_index=True
    )
    return build_proxy_labels(laundering_transactions, attempts)


def test_hi_small_option_b_label_snapshot(real_pattern_labels: pd.DataFrame):
    statuses = real_pattern_labels["label_status"].value_counts().to_dict()

    assert statuses == {
        "excluded_laundering_non_intermediary": 2435,
        "positive": 735,
    }


def test_real_positives_have_auditable_qualifying_evidence(
    real_pattern_labels: pd.DataFrame,
):
    positives = real_pattern_labels.loc[
        real_pattern_labels["proxy_intermediary_label"].eq(1)
    ]

    assert len(positives) == 735
    assert positives["qualifying_attempt_count"].ge(1).all()
    assert positives["qualifying_typologies"].ne("").all()
    assert positives["inbound_txn_count"].ge(1).all()
    assert positives["outbound_txn_count"].ge(1).all()


@pytest.mark.skipif(
    not PROCESSED_LABELS_PATH.exists(),
    reason="Processed HI-Small label table is not available",
)
def test_processed_hi_small_label_table_invariants():
    labels = pd.read_csv(PROCESSED_LABELS_PATH, dtype={"account_id": str})
    allowed_statuses = {
        "positive",
        "negative_unknown",
        "excluded_laundering_non_intermediary",
        "excluded_insufficient_observability",
    }

    assert len(labels) == 515_080
    assert labels["account_id"].is_unique
    assert set(labels["label_status"]) == allowed_statuses

    positive = labels["label_status"].eq("positive")
    negative = labels["label_status"].eq("negative_unknown")
    excluded = labels["label_status"].str.startswith("excluded_")

    assert positive.sum() == 735
    # self-transfers are not inbound/outbound evidence (labeling_protocol 3.1)
    assert negative.sum() == 164_923
    assert labels.loc[positive, "proxy_intermediary_label"].eq(1).all()
    assert labels.loc[negative, "proxy_intermediary_label"].eq(0).all()
    assert labels.loc[excluded, "proxy_intermediary_label"].isna().all()
    assert labels.loc[positive, "qualifying_attempt_count"].ge(1).all()
    assert labels.loc[negative, "qualifying_attempt_count"].eq(0).all()
    assert labels.loc[positive | negative, "inbound_txn_count"].ge(1).all()
    assert labels.loc[positive | negative, "outbound_txn_count"].ge(1).all()


def test_option_a_adds_random_and_bipartite_and_mostly_overlaps_option_b():
    from src.labels.build_proxy import qualifying_events
    attempts = parse_patterns(str(PATTERNS_PATH))
    option_b = qualifying_events(attempts, rule="B")
    option_a = qualifying_events(attempts, rule="A")
    assert option_b.account_id.nunique() == 735
    # Option B also credits FAN-IN/OUT endpoints through cross-attempt outflows, so it is not a subset.
    shared = set(option_b.account_id) & set(option_a.account_id)
    assert len(shared) > 0.9 * option_b.account_id.nunique()
    assert {"RANDOM", "BIPARTITE"} & set(option_a.typology)   # Option A also covers these
    with pytest.raises(ValueError):
        qualifying_events(attempts, rule="C")
