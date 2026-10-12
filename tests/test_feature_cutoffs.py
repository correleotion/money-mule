"""Asserts max(feature_transaction_time) <= cutoff for every feature.

See PLAN.md Section 8 (leakage prevention).
"""

import pandas as pd
import pytest

from src.features.transaction import transaction_features, build_transaction_tables


def ledger():
    return pd.DataFrame([
        ["2022-09-01", "1", "A", "2", "B", 100, "US Dollar", 100, "US Dollar", "Wire"],
        ["2022-09-02", "2", "B", "1", "A", 20, "Euro", 40, "US Dollar", "ACH"],
        ["2022-09-02", "1", "A", "1", "A", 900, "US Dollar", 900, "US Dollar", "Cash"],
        ["2022-09-05", "1", "A", "2", "B", 9999, "US Dollar", 9999, "US Dollar", "Wire"],
    ], columns=["Timestamp", "From Bank", "From Account", "To Bank", "To Account",
                "Amount Received", "Receiving Currency", "Amount Paid", "Payment Currency", "Payment Format"])


WINDOW = {"observation_start": "2022-09-01", "observation_end": "2022-09-04 23:59:59"}
RATES = pd.Series({"US Dollar": 1., "Euro": 2.})


def test_amounts_self_transfers_and_cutoff():
    transactions = ledger()
    features = transaction_features(transactions, WINDOW, RATES)
    a = features.loc["A"]
    assert features.shape == (2, 33)
    assert a.inbound_total == 40
    assert a.outbound_total == 100
    assert a.inbound_std == 0
    assert a.self_transfer_count == 1
    assert a.currency_count == 2
    assert a.cross_currency_share == .5
    assert a.rounded_amount_share == .5
    assert a.amount_concentration == 1
    assert a.format_share_wire == .5
    pd.testing.assert_frame_equal(features, transaction_features(transactions.iloc[:3], WINDOW, RATES))
    transactions["Is Laundering"] = 1
    pd.testing.assert_frame_equal(features, transaction_features(transactions, WINDOW, RATES))


def test_missing_direction_and_self_only():
    transactions = ledger().iloc[[0, 2]].copy()
    transactions.loc[2, ["From Account", "To Account"]] = "C"
    features = transaction_features(transactions, WINDOW, RATES)
    assert features.loc["A", "inbound_txn_count"] == 0
    assert pd.isna(features.loc["A", "inbound_mean"])
    assert features.loc["C", "self_transfer_count"] == 1
    assert features.loc["C", "abs_total_flow"] == 0
    assert pd.isna(features.loc["C", "amount_concentration"])
    assert transaction_features(transactions.iloc[[1]], WINDOW, RATES).shape == (1, 33)
    assert transaction_features(transactions.iloc[:0], WINDOW, RATES).shape == (0, 33)


def test_join_and_train_only_rates():
    transactions = ledger()
    changed = transactions.iloc[1].copy()
    changed["Timestamp"] = "2022-09-06"
    changed["Amount Received"] = 1
    transactions = pd.concat([transactions, changed.to_frame().T], ignore_index=True)
    labels = {"train": pd.DataFrame({"account_id": ["A", "B"], "label": [1, 0]})}
    table = build_transaction_tables(transactions, {"train": WINDOW}, labels)["train"]
    assert table.loc[0, "inbound_total"] == 40
    assert len(table) == 2
    with pytest.raises(ValueError, match="No USD rate"):
        transaction_features(transactions, WINDOW, pd.Series({"US Dollar": 1.}))
