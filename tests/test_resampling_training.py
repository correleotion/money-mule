import json

import numpy as np
import pandas as pd
import pytest
import yaml

from src.evaluation.metrics import ranking_metrics
from src.models.preprocessing import FEATURE_SETS
from src.models.train import resample_training, run_comparison


def test_ranking_metrics_known_ranking():
    result = ranking_metrics([1, 0, 1, 0], [.9, .8, .7, .1], [2, 4])
    assert result['pr_auc_ap'] == pytest.approx((1 + 2 / 3) / 2)
    assert result['precision_at_2'] == .5
    assert result['recall_at_2'] == .5
    assert result['lift_at_2'] == 1
    assert result['recall_at_4'] == 1
    with pytest.raises(ValueError):
        ranking_metrics([0, 0], [.2, .3], [1])
    with pytest.raises(ValueError):
        ranking_metrics([0, 1], [.2, np.nan], [1])


def test_top_k_ties_do_not_use_label_sorted_input_order():
    result = ranking_metrics([1, 1, 0, 0, 0, 0], [.5] * 6, [2])
    reversed_result = ranking_metrics([0, 0, 0, 0, 1, 1], [.5] * 6, [2])
    assert result == reversed_result
    assert result['hits_at_2'] == pytest.approx(2 / 3)
    assert result['precision_at_2'] == pytest.approx(1 / 3)
    assert result['lift_at_2'] == pytest.approx(1)
    boundary = ranking_metrics([1, 1, 0, 0], [.9, .5, .5, .1], [2])
    assert boundary['hits_at_2'] == 1.5


@pytest.mark.parametrize('method', ['bootstrap', 'smote'])
def test_sampling_preserves_negatives_and_hits_exact_target(method):
    rng = np.random.default_rng(7)
    X = rng.normal(size=(30, 3))
    y = np.array([0] * 24 + [1] * 6)
    before = X.copy()
    resampled_X, resampled_y = resample_training(X, y, method, 18, 42)
    assert np.sum(resampled_y == 1) == 18
    np.testing.assert_array_equal(resampled_X[resampled_y == 0], X[y == 0])
    np.testing.assert_array_equal(X, before)
    repeated_X, repeated_y = resample_training(X, y, method, 18, 42)
    np.testing.assert_array_equal(resampled_X, repeated_X)
    np.testing.assert_array_equal(resampled_y, repeated_y)
    if method == 'bootstrap':
        assert all(any(np.array_equal(row, original) for original in X[y == 1])
                   for row in resampled_X[resampled_y == 1])
    else:
        assert any(not any(np.array_equal(row, original) for original in X)
                   for row in resampled_X)


def test_end_to_end_does_not_require_or_evaluate_test(tmp_path):
    rng = np.random.default_rng(5)
    columns = FEATURE_SETS['transaction']
    for split, count, positives in [('train', 60, 10), ('validation', 30, 5)]:
        X = rng.normal(size=(count, len(columns)))
        y = np.array([1] * positives + [0] * (count - positives))
        X[:, 0] += y * 2
        np.savez(tmp_path / f'HI-Small_{split}_transaction_model_inputs.npz',
                 X=X, y=y, account_ids=np.array([str(i) for i in range(count)]),
                 feature_names=np.array(columns))
    config = {'feature_set': 'transaction', 'methods': ['baseline', 'bootstrap', 'smote'],
              'target_positive_counts': [20], 'c_values': [.1], 'seeds': [42, 43],
              'smote_k_neighbors': 5, 'max_iter': 2000, 'capacity_k_values': [5, 10]}
    config_path = tmp_path / 'config.yml'
    config_path.write_text(yaml.safe_dump(config))
    out = tmp_path / 'results'
    summary = run_comparison(config_path, tmp_path, out)
    assert len(summary) == 3
    runs = pd.read_csv(out / 'validation_runs.csv')
    assert len(runs) == 6
    assert runs.positives.eq(5).all()
    assert runs.rows.eq(30).all()
    metadata = json.loads((out / 'run_metadata.json').read_text())
    assert metadata['test_evaluated'] is False
    assert metadata['selected']['seed'] == 42
    assert (out / 'selected_model.joblib').exists()
