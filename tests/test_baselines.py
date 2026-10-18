import numpy as np
import pandas as pd

from src.evaluation.baselines import random_baseline, rule_baseline


def table(n=2000, seed=1):
    rng = np.random.default_rng(seed)
    label = np.zeros(n, dtype=int)
    label[:20] = 1
    return pd.DataFrame({"label": label,
                         "unique_all_counterparties": np.where(label == 1, 50, rng.integers(0, 10, n)),
                         "forwarded_within_24h": np.nan})


def test_random_baseline_matches_prevalence():
    data = table()
    result = random_baseline(data["label"], repeats=300, seed=3)
    assert abs(result["pr_auc_ap"] - 20 / 2000) < 0.01
    assert abs(result["hits_at_100"] - 100 * 20 / 2000) < 0.5


def test_rule_ranks_high_values_first_and_ignores_row_order():
    data = table()
    result = rule_baseline(data, "unique_all_counterparties")
    assert result["hits_at_25"] == 20
    shuffled = data.sample(frac=1, random_state=5)
    assert rule_baseline(shuffled, "unique_all_counterparties")["hits_at_25"] == 20


def test_constant_or_missing_scores_give_lift_one():
    data = table()
    result = rule_baseline(data, "forwarded_within_24h")  # all missing -> constant
    assert result["missing_scores"] == len(data)
    assert abs(result["lift_at_100"] - 1) < 1e-9
