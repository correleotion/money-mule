import numpy as np
import pandas as pd
import pytest

from src.features.temporal_behavior import temporal_behavior_features, _fifo

WINDOW = {"observation_start": "2022-09-01 00:00:00", "observation_end": "2022-09-04 23:59:59"}
RATES = pd.Series({"US Dollar": 1., "Euro": 2.})


def ledger():
    rows = [
        ["2022-09-01 00:00:00", "2", "B", "1", "A", 100., "US Dollar", 100., "US Dollar"],
        ["2022-09-01 00:05:00", "1", "A", "3", "C", 40., "US Dollar", 40., "US Dollar"],
        ["2022-09-01 00:10:00", "1", "A", "4", "D", 30., "US Dollar", 30., "US Dollar"],
        ["2022-09-01 00:20:00", "1", "A", "1", "A", 999., "US Dollar", 999., "US Dollar"],
        ["2022-09-05 00:00:00", "1", "A", "3", "C", 999., "US Dollar", 999., "US Dollar"],
        ["2022-08-31 23:59:59", "2", "B", "1", "A", 999., "US Dollar", 999., "US Dollar"],
    ]
    return pd.DataFrame(rows, columns=["Timestamp", "From Bank", "From Account", "To Bank", "To Account",
                                       "Amount Received", "Receiving Currency", "Amount Paid", "Payment Currency"])


def test_realistic_cashflow_and_cutoffs():
    frame = ledger()
    result = temporal_behavior_features(frame, WINDOW, RATES, ["A"])
    assert result.shape == (1, 34)
    row = result.loc["A"]
    assert row.txn_per_day == .75
    assert row.max_txn_10min == 3
    assert row.mean_inter_arrival == 300
    assert row.active_days_share == .25
    assert row.weekend_share == 0
    assert row.forwarded_within_10min == .7
    assert row.pass_through_ratio == .7
    assert row.retained_amount_share == pytest.approx(.3)
    assert row.holding_time_median == 300
    assert row.holding_time_p90 == 600
    pd.testing.assert_frame_equal(result, temporal_behavior_features(frame.iloc[:3], WINDOW, RATES, ["A"]))
    frame["Is Laundering"] = 1
    frame["typology"] = "SECRET"
    pd.testing.assert_frame_equal(result, temporal_behavior_features(frame, WINDOW, RATES, ["A"]))


def test_fifo_no_reuse_and_split_consolidation():
    holds, weights, fan, split, consolidated = _fifo(
        np.array([0, 100, 200]), np.array([100., 50., 100.]),
        np.array([True, False, False]), [("1", "B"), ("2", "C"), ("3", "D")])
    assert weights.tolist() == [50., 50.]
    assert holds.tolist() == [100, 200]
    assert split and not consolidated and not fan
    _, weights, fan, split, consolidated = _fifo(
        np.array([0, 50, 100, 150]), np.array([50., 50., 75., 25.]),
        np.array([True, True, False, False]), [("1", "B"), ("2", "C"), ("3", "D"), ("4", "E")])
    assert weights.sum() == 100
    assert fan and consolidated


def test_equal_time_cannot_forward_and_late_money_is_censored():
    frame = ledger().iloc[:2].copy()
    frame.loc[1, "Timestamp"] = frame.loc[0, "Timestamp"]
    row = temporal_behavior_features(frame, WINDOW, RATES, ["A"]).loc["A"]
    assert row.pass_through_ratio == 0
    assert row.retained_amount_share == 1
    assert np.isnan(row.holding_time_median)
    frame.loc[0, "Timestamp"] = "2022-09-04 23:59:59"
    row = temporal_behavior_features(frame, WINDOW, RATES, ["A"]).loc["A"]
    assert row.pass_through_ratio == 0


def test_fx_empty_and_validation():
    frame = ledger().iloc[:3].copy()
    frame.loc[0, "Amount Received"] = 50
    frame.loc[0, "Receiving Currency"] = "Euro"
    assert temporal_behavior_features(frame, WINDOW, RATES, ["A"]).loc["A", "pass_through_ratio"] == .7
    assert temporal_behavior_features(frame.iloc[:0], WINDOW, RATES).shape == (0, 34)
    frame.loc[0, "Amount Paid"] = -1
    with pytest.raises(ValueError, match="Invalid amounts"):
        temporal_behavior_features(frame, WINDOW, RATES)


def test_half_window_dormancy_and_fan_sequence():
    frame = ledger().iloc[:3].copy()
    first = frame.iloc[0].copy()
    first["Amount Received"] = first["Amount Paid"] = 50
    second = first.copy()
    second["Timestamp"] = "2022-09-01 00:01:00"
    second["From Account"] = "E"
    outflows = []
    for time, cp, amount in [("00:00:00", "C", 50), ("00:10:00", "D", 25), ("00:20:00", "F", 25)]:
        row = frame.iloc[1].copy()
        row["Timestamp"] = f"2022-09-03 {time}"
        row["To Account"] = cp
        row["Amount Received"] = row["Amount Paid"] = amount
        outflows.append(row)
    row = temporal_behavior_features(pd.DataFrame([first, second] + outflows), WINDOW, RATES, ["A"]).loc["A"]
    assert row.new_counterparty_rate == 1
    assert row.counterparty_churn == 1
    assert row.dormancy_to_burst_indicator == 1
    assert row.fan_in_to_fan_out_indicator == 1
    assert row.near_equal_split_indicator == 1
    assert row.pass_through_ratio == 0
    assert row.retained_amount_share == 0
    assert row.recent_vs_earlier_window_change == pytest.approx(4/3)
