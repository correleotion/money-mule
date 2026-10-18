import numpy as np
import pandas as pd
import pytest
import yaml

from src.evaluation.diagnostics import positive_ranks, audit_model_inputs
from src.models.feature_followup import run_followup
from src.models.preprocessing import FEATURE_SETS, prepare_model_inputs
from src.models.train import run_comparison, fit_classifier, fit_with_budget


def test_positive_ranks_includes_ties_and_all_positive_accounts():
    ranked, positives = positive_ranks([0, 1, 1, 0], [.8, .8, .2, .9], ['a', 'b', 'c', 'd'])
    assert ranked.account_id.tolist() == ['d', 'a', 'b', 'c']
    assert positives['rank'].tolist() == [2.5, 4]
    assert positives['rank_min'].tolist() == [2, 4]
    assert positives['rank_max'].tolist() == [3, 4]
    assert positives.account_id.tolist() == ['b', 'c']


def make_inputs(folder):
    rng = np.random.default_rng(6)
    columns = FEATURE_SETS['transaction_temporal_behavior_graph']
    tables = {}
    for split, count, positives in [('train', 60, 10), ('validation', 30, 5)]:
        table = pd.DataFrame(rng.normal(size=(count, len(columns))), columns=columns)
        table['account_id'] = [str(i) for i in range(count)]
        table['label'] = [1] * positives + [0] * (count - positives)
        table.to_csv(folder / f'HI-Small_{split}_all_features.csv', index=False)
        tables[split] = table
    # Dummy test is used only to satisfy existing preprocessing helper's API;
    # no test file is written, and the follow-up must not require one.
    for feature_set in ['transaction', 'transaction_temporal_behavior_graph']:
        _, prepared = prepare_model_inputs({**tables, 'test': tables['validation']}, feature_set)
        for split in ['train', 'validation']:
            data = prepared[split]
            np.savez(folder / f'HI-Small_{split}_{feature_set}_model_inputs.npz',
                     X=data['X'].to_numpy(), y=data['y'].to_numpy(),
                     account_ids=data['account_ids'].to_numpy(dtype=str),
                     feature_names=np.array(FEATURE_SETS[feature_set]))


def test_input_audit_rejects_mismatched_labels(tmp_path):
    make_inputs(tmp_path)
    assert len(audit_model_inputs(tmp_path, ['transaction'])) == 2
    path = tmp_path / 'HI-Small_validation_all_features.csv'
    table = pd.read_csv(path)
    table.loc[0, 'label'] = 0
    table.to_csv(path, index=False)
    with pytest.raises(AssertionError):
        audit_model_inputs(tmp_path, ['transaction'])


def test_followup_smoke_without_test_files(tmp_path):
    make_inputs(tmp_path)
    config = {'feature_sets': ['transaction', 'transaction_temporal_behavior_graph'],
              'methods': ['baseline', 'bootstrap', 'smote'], 'target_positive_counts': [20],
              'c_values': [.1], 'penalties': ['l1', 'l2'], 'seeds': [42],
              'smote_k_neighbors': 5, 'max_iter': 2000, 'capacity_k_values': [5, 10],
              'shuffle_seeds': [101, 102]}
    path = tmp_path / 'config.yml'
    path.write_text(yaml.safe_dump(config))
    out = tmp_path / 'followup'
    summary = run_followup(path, tmp_path, out)
    assert len(summary) == 12
    assert set(summary.penalty) == {'l1', 'l2'}
    ranks = pd.read_csv(out / 'rank_summary.csv')
    assert len(ranks) == 6
    assert ranks.positives.eq(5).all()
    assert len(pd.read_csv(out / 'label_shuffle.csv')) == 4
    assert not list(tmp_path.glob('*test*model_inputs.npz'))


def test_nonconverged_configurations_are_excluded(tmp_path, monkeypatch):
    import src.models.train as training
    from sklearn.exceptions import ConvergenceWarning
    make_inputs(tmp_path)
    original = training.fit_classifier

    def reject_one_seed(X, y, c, seed, max_iter, penalty='l2'):
        if penalty == 'l1' and seed == 43:
            raise ConvergenceWarning('iteration budget exhausted')
        return original(X, y, c, seed, max_iter, penalty)

    monkeypatch.setattr(training, 'fit_classifier', reject_one_seed)
    config = {'feature_set': 'transaction', 'methods': ['baseline'],
              'target_positive_counts': [20], 'c_values': [.1],
              'penalties': ['l1', 'l2'], 'seeds': [42, 43],
              'smote_k_neighbors': 5, 'max_iter': 2000, 'capacity_k_values': [5, 10]}
    path = tmp_path / 'config.yml'
    path.write_text(yaml.safe_dump(config))
    out = tmp_path / 'results'
    summary = run_comparison(path, tmp_path, out)
    assert summary.penalty.tolist() == ['l2']
    runs = pd.read_csv(out / 'validation_runs.csv')
    assert (runs.status == 'nonconverged').sum() == 1


def test_isolated_fit_matches_and_timeout_stops_worker():
    rng = np.random.default_rng(1)
    X = rng.normal(size=(40, 3))
    y = np.array([0] * 30 + [1] * 10)
    expected = fit_classifier(X, y, .1, 42, 100, 'l2')
    actual = fit_with_budget(X, y, .1, 42, 100, 'l2', timeout_seconds=20)
    np.testing.assert_allclose(actual.predict_proba(X), expected.predict_proba(X))
    with pytest.raises(TimeoutError):
        fit_with_budget(X, y, .1, 42, 100, 'l2', timeout_seconds=.001)


def test_dashboard_capacity_curve_counts_hits_per_review_budget():
    import pandas as pd
    from src.visualization.dashboard_data import capacity_curve
    queue = pd.DataFrame({"rank": range(1, 101), "label": [1 if r in (2, 5, 60) else 0 for r in range(1, 101)]})
    curve = capacity_curve(queue, ks=(5, 50, 100)).set_index("review_k")
    assert curve.proxy_positives_found.tolist() == [2, 2, 3]
    assert curve.loc[5, "precision"] == 0.4 and curve.loc[100, "recall"] == 1.0
