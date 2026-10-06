"""Integration tests for per-snapshot proxy labels (labeling_protocol.md 3.1).

Uses the real HI-Small files and skips cleanly when they are unavailable.
"""
from pathlib import Path

import pandas as pd
import pytest
import yaml

from src.data.parse_patterns import parse_patterns
from src.labels.build_proxy import qualifying_events
from src.labels.snapshot import build_all_snapshot_labels, build_snapshot_labels

TRANSACTIONS_PATH = Path("data/raw/HI-Small_Trans.csv")
PATTERNS_PATH = Path("data/raw/HI-Small_Patterns.txt")
CONFIG_PATH = Path("configs/data.yml")

pytestmark = pytest.mark.skipif(
    not (TRANSACTIONS_PATH.exists() and PATTERNS_PATH.exists()),
    reason="HI-Small raw transactions/patterns are not available",
)


@pytest.fixture(scope="module")
def snapshots() -> dict:
    with CONFIG_PATH.open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)["temporal_design"]["snapshots"]


@pytest.fixture(scope="module")
def transactions() -> pd.DataFrame:
    # Timestamp, From Account, To Account (the two Account columns share a name)
    ledger = pd.read_csv(TRANSACTIONS_PATH, usecols=[0, 2, 4], dtype=str)
    ledger.columns = ["Timestamp", "From Account", "To Account"]
    ledger["Timestamp"] = pd.to_datetime(ledger["Timestamp"])
    return ledger


@pytest.fixture(scope="module")
def attempts() -> list:
    return parse_patterns(str(PATTERNS_PATH))


@pytest.fixture(scope="module")
def default_labels(transactions, attempts, snapshots) -> dict[str, pd.DataFrame]:
    return build_all_snapshot_labels(transactions, attempts, snapshots)


def _counts(labels: dict[str, pd.DataFrame]) -> dict[str, tuple[int, int]]:
    return {
        name: (int(frame["label"].eq(1).sum()), int(frame["label"].eq(0).sum()))
        for name, frame in labels.items()
    }


def test_default_rule_counts(default_labels):
    assert _counts(default_labels) == {
        "train": (83, 395_651),
        "validation": (55, 84_512),
        "test": (41, 84_362),
    }


def test_option_d_recent_activity_counts(transactions, attempts, snapshots):
    labels = build_all_snapshot_labels(
        transactions, attempts, snapshots, recent_activity_days=3
    )
    assert _counts(labels) == {
        "train": (77, 265_870),
        "validation": (55, 84_434),
        "test": (41, 84_275),
    }


def test_without_self_transfers_counts(transactions, attempts, snapshots):
    labels = build_all_snapshot_labels(
        transactions, attempts, snapshots, count_self_transfers=False
    )
    assert _counts(labels) == {
        "train": (46, 141_324),
        "validation": (52, 82_360),
        "test": (41, 82_216),
    }


def test_labels_are_binary_and_accounts_unique(default_labels):
    for frame in default_labels.values():
        assert set(frame["label"]) == {0, 1}
        assert frame["account_id"].is_unique


def test_positives_qualify_inside_label_horizon(default_labels, attempts, snapshots):
    events = qualifying_events(attempts)
    events["qualified_at"] = pd.to_datetime(events["qualified_at"])
    for name, frame in default_labels.items():
        snapshot = snapshots[name]
        in_horizon = events["qualified_at"].between(
            pd.Timestamp(snapshot["label_start"]), pd.Timestamp(snapshot["label_end"])
        )
        positives = set(frame.loc[frame["label"].eq(1), "account_id"])
        assert positives <= set(events.loc[in_horizon, "account_id"])


def test_negatives_never_appear_in_any_attempt(default_labels, attempts):
    attempt_accounts = {account for attempt in attempts for account in attempt.accounts}
    for frame in default_labels.values():
        negatives = set(frame.loc[frame["label"].eq(0), "account_id"])
        assert not negatives & attempt_accounts


def test_labeled_accounts_have_inbound_and_outbound_in_window(
    default_labels, transactions, snapshots
):
    for name, frame in default_labels.items():
        snapshot = snapshots[name]
        window = transactions.loc[
            transactions["Timestamp"].between(
                pd.Timestamp(snapshot["observation_start"]),
                pd.Timestamp(snapshot["observation_end"]),
            )
        ]
        eligible = set(window["From Account"]) & set(window["To Account"])
        assert set(frame["account_id"]) <= eligible


def test_missing_snapshot_key_is_rejected(transactions, attempts):
    events = qualifying_events(attempts)
    with pytest.raises(ValueError, match="Missing snapshot keys"):
        build_snapshot_labels(
            transactions, events, set(), {"observation_start": "2022-09-01"}
        )
