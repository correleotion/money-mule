import json

import numpy as np
import pandas as pd
import yaml

from src.evaluation.uncertainty import paired_bootstrap
from src.features.temporal_behavior import BEHAVIORAL_COLUMNS
from src.models.preprocessing import FEATURE_SETS, prepare_model_inputs
from src.models.robustness import variant_columns, run_robustness
from src.evaluation.error_analysis import attach_horizon_typologies


def test_e5_removes_all_flagged_columns_and_cleaning_preserves_other_columns():
    columns = FEATURE_SETS['transaction_temporal_behavior']
    assert [len(variant_columns(columns, v)) for v in
            ['original', 'cleaned', 'e5', 'e5_cleaned']] == [67, 64, 48, 46]
    removed = set(BEHAVIORAL_COLUMNS) | {'inbound_txn_count', 'outbound_txn_count'}
    assert not removed & set(variant_columns(columns, 'e5'))
    assert 'recency_inbound' in variant_columns(columns, 'e5')
    assert 'forwarded_within_24h' in variant_columns(columns, 'cleaned')
    assert 'pass_through_ratio' not in variant_columns(columns, 'cleaned')


def test_paired_bootstrap_identical_models_have_zero_difference_and_fixed_classes():
    y = np.array([1, 1, 0, 0, 0, 0])
    scores = np.array([.8, .3, .6, .4, .2, .1])
    draws, intervals, differences = paired_bootstrap(y, {'a': scores, 'b': scores},
        repeats=20, seed=7, k_values=[2], reference='a')
    assert draws.positives.eq(2).all() and draws.rows.eq(6).all()
    assert differences[['estimate', 'lower_95', 'upper_95']].eq(0).all().all()
    repeated, _, _ = paired_bootstrap(y, {'a': scores, 'b': scores},
        repeats=20, seed=7, k_values=[2], reference='a')
    pd.testing.assert_frame_equal(draws, repeated)
    assert (intervals.lower_95 <= intervals.upper_95).all()


def test_error_typology_uses_only_qualification_horizon():
    details = pd.DataFrame({'account_id': ['a', 'b'], 'rank': [2, 200]})
    events = pd.DataFrame({'account_id': ['a', 'a', 'b', 'b'],
                           'typology': ['STACK', 'CYCLE', 'FAN-OUT', 'STACK'],
                           'attempt_id': [1, 2, 3, 4],
                           'qualified_at': ['2022-09-08', '2022-09-09', '2022-09-08', '2022-09-08']})
    enriched = attach_horizon_typologies(details, events, '2022-09-08', '2022-09-08 23:59:59')
    assert enriched.qualifying_typologies.tolist() == ['STACK', 'FAN-OUT|STACK']
    assert enriched.horizon_attempt_count.tolist() == [1, 2]
    pd.testing.assert_frame_equal(enriched, attach_horizon_typologies(
        enriched, events, '2022-09-08', '2022-09-08 23:59:59'))


def test_robustness_end_to_end_without_test_data(tmp_path):
    rng = np.random.default_rng(5)
    feature_set = 'transaction_temporal_behavior'
    columns = FEATURE_SETS[feature_set]
    tables = {}
    for split, n, positives in [('train', 60, 10), ('validation', 30, 5)]:
        table = pd.DataFrame(rng.normal(size=(n, len(columns))), columns=columns)
        table['format_share_reinvestment'] = 0
        table['pass_through_ratio'] = table['forwarded_within_24h']
        table['txn_per_hour'] = table['txn_per_day'] / 24
        table['account_id'] = [str(i) for i in range(n)]
        table['label'] = [1] * positives + [0] * (n - positives)
        table.to_csv(tmp_path / f'HI-Small_{split}_all_features.csv', index=False)
        tables[split] = table
    _, prepared = prepare_model_inputs({**tables, 'test': tables['validation']}, feature_set)
    for split in ['train', 'validation']:
        data = prepared[split]
        np.savez(tmp_path / f'HI-Small_{split}_{feature_set}_model_inputs.npz',
                 X=data['X'].to_numpy(), y=data['y'].to_numpy(),
                 account_ids=data['account_ids'].to_numpy(dtype=str), feature_names=np.array(columns))
    config = {'source_feature_set': feature_set, 'variants': ['original', 'cleaned', 'e5', 'e5_cleaned'],
              'methods': ['baseline', 'bootstrap', 'smote'], 'target_positive_count': 20,
              'C': .1, 'penalty': 'l1', 'seeds': [42, 43], 'smote_k_neighbors': 5,
              'max_iter': 1000, 'capacity_k_values': [5, 10],
              'bootstrap_repeats': 5, 'bootstrap_seed': 7,
              'retry_candidates': [{'feature_set': feature_set, 'method': 'baseline', 'C': .1, 'penalty': 'l2'}]}
    config_path = tmp_path / 'config.yml'
    config_path.write_text(yaml.safe_dump(config))
    out = tmp_path / 'results'
    summary = run_robustness(config_path, tmp_path, out)
    assert len(summary) == 12
    assert len(pd.read_csv(out / 'ablation_runs.csv')) == 24
    assert len(pd.read_csv(out / 'bootstrap_draws.csv')) == 20
    assert len(pd.read_csv(out / 'positive_error_analysis.csv')) == 5
    assert len(pd.read_csv(out / 'budget_retries.csv')) == 2
    assert json.loads((out / 'metadata.json').read_text())['test_evaluated'] is False
    assert not list(tmp_path.glob('*test*model_inputs.npz'))
