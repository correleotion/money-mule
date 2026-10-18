import json

import numpy as np
import pandas as pd
import pytest
import yaml

from src.models.preprocessing import FEATURE_SETS
from src.models.rf_sparse_features import MASK_COLUMNS, reliability_features, prepare_variant, run


def test_mask_boundary_keeps_other_features_rows_and_source_unchanged():
    names = FEATURE_SETS['transaction_temporal_behavior']
    table = pd.DataFrame(2., index=range(4), columns=names)
    table['label'] = [1, 0, 1, 0]
    original = table.copy(deep=True)
    counts = np.array([0, 2, 3, 4])
    masked = reliability_features(table, counts, 'masked')
    assert len(MASK_COLUMNS) == 11
    assert masked.loc[:2, MASK_COLUMNS].isna().all().all()
    assert masked.loc[3].eq(2).all()
    assert masked.drop(columns=MASK_COLUMNS).eq(2).all().all()
    assert 'label' not in masked and masked.shape == (4, 67)
    flagged = reliability_features(table, counts, 'masked_indicator')
    assert flagged.shape == (4, 68)
    assert flagged.sparse_account_indicator.tolist() == [1, 1, 1, 0]
    pd.testing.assert_frame_equal(table, original)
    pd.testing.assert_frame_equal(reliability_features(table, counts, 'original'), table[names])


def test_validation_cannot_change_fitted_medians_or_scaler():
    names = FEATURE_SETS['transaction_temporal_behavior']
    tables = {'train': pd.DataFrame([np.full(67, x) for x in [1., 10., 20.]], columns=names),
              'validation': pd.DataFrame(1000., index=range(2), columns=names)}
    counts = {'train': np.array([2, 4, 5]), 'validation': np.array([2, 4])}
    pipeline, matrices, _ = prepare_variant(tables, counts, 'masked')
    j = names.index(MASK_COLUMNS[0])
    assert pipeline[0].statistics_[j] == 15
    assert matrices['validation'][0, j] == pytest.approx(0.)
    tables['validation'].loc[:, :] = -5000.
    changed, transformed, _ = prepare_variant(tables, counts, 'masked')
    np.testing.assert_array_equal(changed[0].statistics_, pipeline[0].statistics_)
    np.testing.assert_array_equal(changed[1].mean_, pipeline[1].mean_)
    np.testing.assert_array_equal(transformed['train'], matrices['train'])


def test_rejects_bad_counts_or_variant():
    table = pd.DataFrame(0., index=range(2), columns=FEATURE_SETS['transaction_temporal_behavior'])
    for counts in [[1], [1, np.nan], [-1, 2], [1.5, 2]]:
        with pytest.raises(ValueError, match='counts'):
            reliability_features(table, counts, 'masked')
    with pytest.raises(ValueError, match='variant'):
        reliability_features(table, [1, 2], 'other')


def test_end_to_end_needs_no_test_and_reproduces_original_inputs(tmp_path):
    names = FEATURE_SETS['transaction_temporal_behavior']
    rng = np.random.default_rng(7)
    tables, counts = {}, {}
    for split, n, positives in [('train', 130, 12), ('validation', 110, 6)]:
        table = pd.DataFrame(rng.normal(size=(n, 67)), columns=names)
        table['inbound_txn_count'] = np.where(np.arange(n) % 3 == 0, 1, 5)
        table['outbound_txn_count'] = 1
        table['label'] = [1] * positives + [0] * (n - positives)
        table['account_id'] = [f'{split}_{i}' for i in range(n)]
        tables[split] = table
        counts[split] = table.inbound_txn_count.to_numpy() + 1
        table.to_csv(tmp_path / f'HI-Small_{split}_all_features.csv', index=False)
    _, matrices, _ = prepare_variant(tables, counts, 'original')
    for split, table in tables.items():
        np.savez(tmp_path / f'HI-Small_{split}_transaction_temporal_behavior_model_inputs.npz',
                 X=matrices[split], y=table.label.to_numpy(),
                 account_ids=table.account_id.to_numpy(dtype=str), feature_names=np.array(names))
    config = {'feature_set': 'transaction_temporal_behavior', 'variants': ['original', 'masked', 'masked_indicator'],
              'random_forest': {'n_estimators': 3, 'min_samples_leaf': 2, 'max_features': 'sqrt'},
              'seeds': [42, 43], 'smote_target_positive_count': 2250, 'smote_k_neighbors': 5,
              'sparse_max_transactions': 3, 'capacity_k_values': [25, 100], 'bootstrap_repeats': 3,
              'bootstrap_seed': 42, 'reference_sparse_false_positives_at_100': 57, 'minimum_hits_at_100': 12}
    path = tmp_path / 'config.yml'
    path.write_text(yaml.safe_dump(config))
    out = tmp_path / 'out'
    result = run(path, tmp_path, out)
    assert len(result) == 3
    seeds = pd.read_csv(out / 'per_seed_metrics.csv')
    assert len(seeds) == 6 and seeds.train_positives.eq(2250).all()
    assert seeds.groupby('arm').features.first().to_dict() == {'original': 67, 'masked': 67, 'masked_indicator': 68}
    assert len(pd.read_csv(out / 'bootstrap_draws.csv')) == 9
    meta = json.loads((out / 'metadata.json').read_text())
    assert meta['test_evaluated'] is False and meta['original_inputs_reproduced'] is True
    assert not list(tmp_path.glob('*test*model_inputs.npz'))
