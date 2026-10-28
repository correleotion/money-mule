"""Verify memory-bounded execution preserves the declared statistical recipe."""
import numpy as np
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.models.calendar_training import fit_column_statistics, transform_blocks, smote_to_disk
from src.models.calendar_training import prepare_arm
from src.models.train import resample_training


def test_column_preprocessing_matches_train_only_pipeline(tmp_path):
    rng = np.random.default_rng(42)
    train = rng.normal(size=(103, 7))
    train[::4, 1] = np.nan
    train[:, 2] = np.nan
    train[:, 3] = 17
    validation = rng.normal(size=(31, 7)) * 1e6
    validation[::3, 4] = np.nan
    pipeline = make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True), StandardScaler())
    expected_train = pipeline.fit_transform(train)
    expected_validation = pipeline.transform(validation)
    statistics = fit_column_statistics(train)
    actual_train = np.empty_like(train)
    actual_validation = np.empty_like(validation)
    transform_blocks(train, actual_train, statistics, block_rows=13)
    transform_blocks(validation, actual_validation, statistics, block_rows=11)
    np.testing.assert_allclose(actual_train, expected_train, atol=1e-12, rtol=1e-12)
    np.testing.assert_allclose(actual_validation, expected_validation, atol=1e-9, rtol=1e-12)


def test_disk_smote_keeps_every_original_row_and_exact_synthetics(tmp_path):
    rng = np.random.default_rng(42)
    X = rng.normal(size=(257, 9))
    y = np.array([0] * 257, dtype=np.int8)
    y[[1, 3, 7, 11, 37, 42, 59, 80, 99, 101, 180, 201]] = 1
    for seed in [42, 43, 44]:
        expected_X, expected_y = resample_training(X, y, 'smote', 45, seed)
        actual_X, actual_y = smote_to_disk(X, y, 45, seed, tmp_path / f'smote_{seed}.npy')
        np.testing.assert_array_equal(actual_y, expected_y)
        np.testing.assert_array_equal(actual_X, expected_X)
        np.testing.assert_array_equal(actual_X[:len(X)], X)
        assert int((actual_y == 0).sum()) == int((y == 0).sum())


def test_training_arm_retains_repeated_rows_and_fits_no_validation_statistics(tmp_path):
    import json
    import pandas as pd
    work, out = tmp_path / 'work', tmp_path / 'out'
    work.mkdir()
    out.mkdir()
    rng = np.random.default_rng(17)
    columns = ['feature_a', 'feature_b']
    tables = {}
    names = ['train', 'train_2', 'train_3', 'train_4']
    for index, name in enumerate(names):
        table = pd.DataFrame(rng.normal(size=(112, 2)) + index, columns=columns)
        table['account_id'] = [f'p{i}' for i in range(12)] + [f'n{i}' for i in range(100)]
        table['label'] = [1] * 12 + [0] * 100
        table.loc[::7, 'feature_b'] = np.nan
        table.to_pickle(work / f'{name}_features.pkl')
        tables[name] = table
    validation = tables['train'].head(30).copy()
    validation['feature_a'] += 1e6
    validation.to_pickle(work / 'validation_features.pkl')
    population = pd.DataFrame([dict(snapshot=name, rows=len(table)) for name, table in tables.items()]
                              + [dict(snapshot='validation', rows=len(validation))])
    population.to_csv(out / 'population_summary.csv', index=False)
    (out / 'features_complete.json').write_text(json.dumps({'hashes': {name: name for name in names + ['validation']}}))
    config = {'train_names': names, 'smote_target': 90}
    for arm in ['single', 'four']:
        path, counts = prepare_arm(config, arm, work, out, columns)
        train = pd.concat([tables[n] for n in (['train'] if arm == 'single' else names)])
        pipeline = make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True), StandardScaler())
        expected = pipeline.fit_transform(train[columns])
        np.testing.assert_allclose(np.load(path / 'X.npy'), expected, rtol=1e-12, atol=1e-12)
        np.testing.assert_allclose(np.load(path / 'V.npy'), pipeline.transform(validation[columns]), rtol=1e-12, atol=1e-9)
        np.testing.assert_array_equal(np.load(path / 'y.npy'), train.label)
        assert counts['unique_accounts'] == 112
        assert counts['unique_positive_accounts'] == 12
        assert counts['repeated_account_rows'] == (0 if arm == 'single' else 336)
