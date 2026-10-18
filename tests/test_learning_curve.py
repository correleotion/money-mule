import numpy as np
import pandas as pd
import pytest

from src.models.learning_curve import reading, subsample_positives


def test_subsample_keeps_all_negatives_and_requested_positives():
    y = np.array([0] * 50 + [1] * 10)
    rows = subsample_positives(y, 4, np.random.default_rng(0))
    assert (y[rows] == 0).sum() == 50
    assert (y[rows] == 1).sum() == 4
    assert len(np.unique(rows)) == len(rows)
    with pytest.raises(ValueError):
        subsample_positives(y, 11, np.random.default_rng(0))


def summary(ap, sd25):
    return pd.DataFrame({"train_positives": [15, 25, 35, 45], "ap_mean": ap,
                         "ap_sd": [0.01, sd25, 0.01, 0.0]})


def test_reading_rule():
    assert reading(summary([0.02, 0.04, 0.06, 0.09], 0.01)) == "still rising"
    assert reading(summary([0.08, 0.09, 0.09, 0.09], 0.01)) == "flat"
    assert reading(summary([0.02, 0.04, 0.10, 0.09], 0.01)) == "unclear"
