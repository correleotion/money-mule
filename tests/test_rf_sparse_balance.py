import json

import numpy as np
import pandas as pd
import pytest
import yaml

from src.evaluation.sparse_ranking import sparse_ranking_metrics, paired_sparse_bootstrap
from src.models.preprocessing import FEATURE_SETS
from src.models.rf_sparse_balance import raw_window_counts, assess_candidate, run


def test_tied_composition_is_order_independent_and_accounts_for_all_review_slots():
    y = np.array([1, 0, 0, 0])
    scores = np.ones(4)
    sparse = np.array([True, True, False, False])
    result = sparse_ranking_metrics(y, scores, sparse, [2])
    assert result['hits_at_2'] == .5
    assert result['false_positives_at_2'] == 1.5
    assert result['sparse_false_positives_at_2'] == .5
    assert result['sparse_true_positives_at_2'] == .5
    assert result['nonsparse_false_positives_at_2'] == 1
    assert sparse_ranking_metrics(y[::-1], scores, sparse[::-1], [2]) == result
    with pytest.raises(ValueError):
        sparse_ranking_metrics(y, scores, sparse[:2], [2])


def test_paired_bootstrap_identical_arms_have_zero_differences():
    y = np.array([1, 1, 0, 0, 0, 0])
    sparse = np.array([True, False, True, False, True, False])
    scores = np.array([.9, .3, .8, .7, .2, .1])
    draws, _, delta = paired_sparse_bootstrap(y, {'ref': scores, 'candidate': scores}, sparse,
                                             repeats=10, seed=7, k_values=[2], reference='ref')
    assert draws.rows.eq(6).all() and draws.positives.eq(2).all()
    assert delta[['estimate', 'lower_95', 'upper_95']].eq(0).all().all()


def test_success_needs_both_operational_constraints_and_ap_evidence():
    config = {'minimum_hits_at_100': 12, 'reference_sparse_false_positives_at_100': 57}
    ref = {'hits_at_100': 12, 'sparse_false_positives_at_100': 57}
    candidate = {'hits_at_100': 12, 'sparse_false_positives_at_100': 30}
    assert assess_candidate(candidate, ref, .001, [.01, .02, .03], config)['all_success_criteria_met']
    assert not assess_candidate(candidate, ref, -.001, [.01, .02, .03], config)['all_success_criteria_met']
    assert not assess_candidate(candidate, ref, .001, [.01, -.02, .03], config)['all_success_criteria_met']
    assert not assess_candidate({**candidate, 'hits_at_100': 11}, ref, .001, [.01] * 3, config)['all_success_criteria_met']
    assert not assess_candidate({**candidate, 'sparse_false_positives_at_100': 57}, ref, .001, [.01] * 3, config)['all_success_criteria_met']


def test_raw_counts_join_by_id_and_reject_inconsistent_labels(tmp_path):
    inputs = {'account_ids': np.array(['a', 'b']), 'y': np.array([1, 0])}
    table = pd.DataFrame({'account_id': ['b', 'a'], 'label': [0, 1],
                          'inbound_txn_count': [5, 1], 'outbound_txn_count': [4, 1]})
    path = tmp_path / 'HI-Small_validation_all_features.csv'
    table.to_csv(path, index=False)
    np.testing.assert_array_equal(raw_window_counts(tmp_path, 'validation', inputs), [2, 9])
    table.loc[0, 'label'] = 1
    table.to_csv(path, index=False)
    with pytest.raises(ValueError, match='labels'):
        raw_window_counts(tmp_path, 'validation', inputs)


def test_validation_only_end_to_end_without_test_inputs(tmp_path):
    rng = np.random.default_rng(7)
    names = FEATURE_SETS['transaction_temporal_behavior']
    for split, n, positives in [('train', 220, 12), ('validation', 120, 6)]:
        y = np.array([1] * positives + [0] * (n - positives))
        ids = np.array([f'{split}_{i}' for i in range(n)])
        X = rng.normal(size=(n, len(names)))
        X[:, 0] += y * 2
        np.savez(tmp_path / f'HI-Small_{split}_transaction_temporal_behavior_model_inputs.npz',
                 X=X, y=y, account_ids=ids, feature_names=np.array(names))
        table = pd.DataFrame({'account_id': ids, 'label': y, 'outbound_txn_count': 1,
                              'inbound_txn_count': np.where(np.arange(n) % 3 == 0, 1, 5)})
        table.sample(frac=1, random_state=42).to_csv(tmp_path / f'HI-Small_{split}_all_features.csv', index=False)
    config = {'feature_set': 'transaction_temporal_behavior', 'random_forest': {
        'n_estimators': 3, 'min_samples_leaf': 2, 'max_features': 'sqrt'},
        'seeds': [42, 43], 'class_weights': [1, 5], 'smote_target_positive_count': 2250,
        'smote_k_neighbors': 5, 'sparse_max_transactions': 3, 'capacity_k_values': [25, 100],
        'bootstrap_repeats': 5, 'bootstrap_seed': 42,
        'reference_sparse_false_positives_at_100': 57, 'minimum_hits_at_100': 12}
    config_path = tmp_path / 'config.yml'
    config_path.write_text(yaml.safe_dump(config))
    out = tmp_path / 'results'
    result = run(config_path, tmp_path, out)
    assert len(result) == 3
    rows = pd.read_csv(out / 'per_seed_metrics.csv')
    assert len(rows) == 6 and rows.rows.eq(120).all() and rows.positives.eq(6).all()
    assert rows[rows.arm != 'smote_2250'].train_positives.eq(12).all()
    assert rows[rows.arm == 'smote_2250'].train_positives.eq(2250).all()
    assert len(pd.read_csv(out / 'bootstrap_draws.csv')) == 15
    assert len(pd.read_csv(out / 'success_criteria.csv')) == 2
    assert json.loads((out / 'metadata.json').read_text())['test_evaluated'] is False
    assert not list(tmp_path.glob('*test*model_inputs.npz'))
