import json

import numpy as np
import pandas as pd
import pytest
import yaml

from src.models.balance_comparison import (_training_data, run_balance_comparison,
                                           synthetic_constraint_violations)
from src.models.preprocessing import FEATURE_SETS, prepare_model_inputs


def test_class_weight_keeps_rows_and_matches_sampler_balance():
    rng = np.random.default_rng(3)
    X = rng.normal(size=(40, 3))
    y = np.array([1] * 8 + [0] * 32)
    X_w, y_w, weight = _training_data(X, y, 'class_weight', 24, 42, 5)
    assert X_w is X and y_w is y
    assert weight == {0: 1.0, 1: 3.0}
    _, y_s, none = _training_data(X, y, 'smote', 24, 42, 5)
    assert none is None
    # Same total positive mass for weighting and oversampling.
    assert weight[1] * y.sum() == y_s.sum()
    assert np.sum(y_s == 0) == 32


def test_constraint_check_flags_fractional_counts_and_flags():
    real = np.array([[0, 2, .5], [1, 3, .1], [1, 7, .9]], dtype=float)
    synthetic = np.array([[.5, 4, .3], [1, 2.5, .2], [0, 5, .4]])
    result = synthetic_constraint_violations(real, synthetic, ['flag', 'count', 'share'])
    assert (result['integer_columns'], result['binary_columns']) == (2, 1)
    assert result['share_fractional_integer'] == pytest.approx(2 / 3)
    assert result['share_fractional_binary'] == pytest.approx(1 / 3)
    assert result['fractional_integer_columns'] == ['flag', 'count']


def test_balance_comparison_end_to_end_without_test_data(tmp_path):
    rng = np.random.default_rng(5)
    feature_set = 'transaction_temporal_behavior'
    columns = FEATURE_SETS[feature_set]
    tables = {}
    for split, n, positives in [('train', 60, 10), ('validation', 30, 5)]:
        table = pd.DataFrame(rng.normal(size=(n, len(columns))), columns=columns)
        table['inbound_txn_count'] = rng.integers(0, 9, n)
        table['account_id'] = [str(i) for i in range(n)]
        table['label'] = [1] * positives + [0] * (n - positives)
        tables[split] = table
    pipeline, prepared = prepare_model_inputs({**tables, 'test': tables['validation']}, feature_set)
    for split in ['train', 'validation']:
        data = prepared[split]
        np.savez(tmp_path / f'HI-Small_{split}_{feature_set}_model_inputs.npz',
                 X=data['X'].to_numpy(), y=data['y'].to_numpy(),
                 account_ids=data['account_ids'].to_numpy(dtype=str), feature_names=np.array(columns))
    import joblib
    joblib.dump(pipeline, tmp_path / 'pre.pkl')
    config = {'source_feature_set': feature_set, 'variants': ['original', 'e5'],
              'methods': ['baseline', 'class_weight', 'bootstrap', 'smote'],
              'target_positive_counts': [20, 50], 'C': .1, 'penalty': 'l1', 'seeds': [42, 43],
              'smote_k_neighbors': 5, 'max_iter': 1000, 'capacity_k_values': [5, 10],
              'preprocessing_path': str(tmp_path / 'pre.pkl')}
    config_path = tmp_path / 'config.yml'
    config_path.write_text(yaml.safe_dump(config))
    out = tmp_path / 'results'
    summary = run_balance_comparison(config_path, tmp_path, out)
    runs = pd.read_csv(out / 'balance_runs.csv')
    # Per variant: baseline x 2 seeds + 3 methods x 2 targets x 2 seeds.
    assert len(runs) == 2 * (2 + 12)
    assert len(summary) == 2 * (1 + 6)
    weighted = runs[runs.method == 'class_weight']
    assert weighted.train_rows.eq(60).all() and weighted.train_positive_rows.eq(10).all()
    assert sorted(weighted.positive_weight.unique()) == [2.0, 5.0]
    sampled = runs[runs.method.isin(['bootstrap', 'smote'])]
    assert (sampled.train_rows - sampled.train_positive_rows).eq(50).all()
    violations = pd.read_csv(out / 'smote_constraint_violations.csv')
    assert len(violations) == 4
    # E5 drops inbound_txn_count, the only integer column in this fake data.
    assert violations[violations.variant == 'original'].share_fractional_integer.gt(0).all()
    assert violations[violations.variant == 'e5'].share_fractional_integer.eq(0).all()
    drift = pd.read_csv(out / 'coefficient_drift.csv')
    assert drift[drift.target_positive_count == 20].top10_overlap_vs_reference.eq(1).all()
    assert json.loads((out / 'metadata.json').read_text())['test_evaluated'] is False
    assert not list(tmp_path.glob('*test*model_inputs.npz'))
