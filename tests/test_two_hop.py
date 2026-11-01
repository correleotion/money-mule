import numpy as np
import pandas as pd

from src.features.two_hop import two_hop_features


def _w(rows):
    return pd.DataFrame(rows, columns=["From Bank", "From Account", "To Bank", "To Account", "Timestamp"]
                        ).assign(Timestamp=lambda d: pd.to_datetime(d.Timestamp))


def _row(f, a):
    return f[f.account_id == a].iloc[0]


def test_time_order_and_distinctness():
    w = _w([("1", "V", "1", "R", "2022-09-01 10:00"), ("1", "R", "1", "X", "2022-09-01 12:00"),
            ("1", "R", "1", "Y", "2022-09-01 08:00"),      # earlier than V->R: not time-respecting
            ("1", "S", "1", "V", "2022-09-01 09:00"), ("1", "W", "1", "S", "2022-09-01 07:00"),
            ("1", "R", "1", "V", "2022-09-01 13:00"),      # reciprocal after V->R
            ("1", "V", "1", "V", "2022-09-01 14:00")])     # self-transfer ignored
    f = two_hop_features(w, ["V"])
    r = _row(f, "V")
    assert np.isclose(r.two_hop_out_reach, np.log1p(1))      # only X (V excluded, Y too early)
    assert np.isclose(r.two_hop_in_reach, np.log1p(1))       # W->S->V
    assert np.isclose(r.timed_reciprocal_partners, np.log1p(1))
    assert len(f) == 1                                       # non-focal accounts are not returned


def test_zero_when_no_paths():
    f = two_hop_features(_w([("1", "A", "1", "B", "2022-09-01 10:00")]), ["A", "B"])
    assert (f[["two_hop_out_reach", "two_hop_in_reach", "timed_reciprocal_partners"]] == 0).all().all()
