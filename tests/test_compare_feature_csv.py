import numpy as np
import pandas as pd

from src.evaluation.compare_feature_csv import compare


def _frame():
    return pd.DataFrame({"account_id": ["a", "b", "c"], "label": [0, 1, 0],
                         "x": [1.0, np.nan, 3.0], "y": [0.1, 0.2, 0.3]})


def test_tiny_float_noise_and_row_order_are_equivalent():
    a, b = _frame(), _frame().iloc[::-1].reset_index(drop=True)
    b["y"] = b["y"] + 1e-13
    ok, problems, table = compare(a, b)
    assert ok and not problems and table.within_tolerance.all()


def test_real_differences_are_reported():
    base = _frame()
    changed = _frame()
    changed.loc[0, "y"] = 0.5
    assert not compare(base, changed)[0]
    nan_moved = _frame()
    nan_moved.loc[[0, 1], "x"] = [np.nan, 2.0]
    assert not compare(base, nan_moved)[0]
    assert not compare(base, base.drop(columns="y"))[0]
    assert not compare(base, base.iloc[:2])[0]
    renamed = _frame().assign(account_id=["a", "b", "z"])
    assert "sets differ" in compare(base, renamed)[1][0]
