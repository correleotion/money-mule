"""Disk-backed median/scaling and exact minority-only SMOTE construction.

All original rows remain in order. Only the allocation strategy differs from
the ordinary sklearn/imblearn pipeline; the resampling recipe is unchanged.
"""
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler

from src.models.train import resample_training


def verify_runtime(out):
    import sys
    import sklearn
    import imblearn
    import pyarrow
    versions = dict(python=sys.version.split()[0], numpy=np.__version__, pandas=pd.__version__,
                    sklearn=sklearn.__version__, imblearn=imblearn.__version__, pyarrow=pyarrow.__version__)
    path = Path(out) / 'runtime_versions.json'
    if path.exists() and json.loads(path.read_text()) != versions:
        raise ValueError('Runtime versions changed; do not mix experiment checkpoints')
    if not path.exists():
        path.write_text(json.dumps(versions, indent=2))
    return versions


def fit_column_statistics(raw):
    medians, means, scales, variances = [], [], [], []
    for column in range(raw.shape[1]):
        imputer = SimpleImputer(strategy='median', keep_empty_features=True)
        values = imputer.fit_transform(np.asarray(raw[:, column:column+1]))
        scaler = StandardScaler().fit(values)
        medians.append(imputer.statistics_[0])
        means.append(scaler.mean_[0])
        scales.append(scaler.scale_[0])
        variances.append(scaler.var_[0])
    return dict(medians=np.array(medians), means=np.array(means),
                scales=np.array(scales), variances=np.array(variances))


def transform_blocks(raw, output, statistics, block_rows=25000):
    for start in range(0, len(raw), block_rows):
        end = min(start + block_rows, len(raw))
        values = np.array(raw[start:end], dtype=np.float64, copy=True)
        values = np.where(np.isnan(values), statistics['medians'], values)
        values -= statistics['means']
        values /= statistics['scales']
        if not np.isfinite(values).all():
            raise ValueError('Nonfinite transformed inputs')
        output[start:end] = values
    if isinstance(output, np.memmap):
        output.flush()


def smote_to_disk(X, y, target, seed, path, k_neighbors=5):
    """Generate identical synthetic points without copying every negative in RAM."""
    positive = np.flatnonzero(y == 1)
    negative = np.flatnonzero(y == 0)
    if not k_neighbors < len(positive) < target or not len(negative):
        raise ValueError('Frozen SMOTE requires both classes and 5 < positives < target')
    # SMOTE's neighbor graph and RNG for class 1 use class 1 alone. Real class-0
    # rows are supplied only for the public sampler's two-class validation;
    # every original negative is then copied into the disk-backed result.
    selected_negative = negative[:min(len(negative), target + 1)]
    small = np.vstack([X[selected_negative], X[positive]])
    labels = np.r_[np.zeros(len(selected_negative), dtype=y.dtype), np.ones(len(positive), dtype=y.dtype)]
    generated, _ = resample_training(small, labels, 'smote', target, seed, k_neighbors)
    synthetic = generated[-(target - len(positive)):]
    result = np.lib.format.open_memmap(path, mode='w+', dtype=np.float64,
        shape=(len(X) + len(synthetic), X.shape[1]))
    for start in range(0, len(X), 25000):
        end = min(start + 25000, len(X))
        result[start:end] = X[start:end]
    result[len(X):] = synthetic
    result.flush()
    return result, np.r_[y, np.ones(len(synthetic), dtype=y.dtype)]


def prepare_arm(config, arm, work, out, columns):
    work, out = Path(work), Path(out)
    target = work / f'inputs_{arm}'
    target.mkdir(exist_ok=True)
    complete = target / 'complete.json'
    signature = json.loads((out / 'features_complete.json').read_text())
    if complete.exists():
        saved = json.loads(complete.read_text())
        if saved['feature_hashes'] != signature['hashes'] or saved['columns'] != columns:
            raise ValueError('Cached training inputs do not match frozen feature tables')
        return target, saved['population']
    names = ['train'] if arm == 'single' else config['train_names']
    population = pd.read_csv(out / 'population_summary.csv').set_index('snapshot')
    total = int(population.loc[names, 'rows'].sum())
    validation_rows = int(population.loc['validation', 'rows'])
    raw = np.lib.format.open_memmap(target / 'raw.npy', mode='w+', dtype=np.float64, shape=(total, len(columns)))
    y = np.lib.format.open_memmap(target / 'y.npy', mode='w+', dtype=np.int8, shape=(total,))
    seen, positive_ids, negative_ids, offset = set(), set(), set(), 0
    for name in names:
        table = pd.read_pickle(work / f'{name}_features.pkl')
        assert table.account_id.is_unique and table.label.isin([0, 1]).all()
        pos = set(table.loc[table.label.eq(1), 'account_id'])
        neg = set(table.loc[table.label.eq(0), 'account_id'])
        if pos & negative_ids or neg & positive_ids:
            raise ValueError('Conflicting labels across training snapshots')
        positive_ids.update(pos)
        negative_ids.update(neg)
        seen.update(table.account_id)
        for start in range(0, len(table), 25000):
            values = table.iloc[start:start+25000][columns].to_numpy(dtype=np.float64)
            if np.isinf(values).any():
                raise ValueError('Infinite raw training feature')
            raw[offset+start:offset+start+len(values)] = values
        y[offset:offset+len(table)] = table.label.to_numpy(dtype=np.int8)
        offset += len(table)
        del table, pos, neg
    raw.flush()
    y.flush()
    counts = dict(arm=arm, rows=total, positives=int(y.sum()), unique_accounts=len(seen),
        unique_positive_accounts=len(positive_ids), repeated_account_rows=total-len(seen))
    del seen, positive_ids, negative_ids
    if not 5 < y.sum() < config['smote_target']:
        raise ValueError('Positive count incompatible with frozen SMOTE target; no automatic adjustment')
    counts.update(negative_rows=total-counts['positives'],
        synthetic_positive_rows=config['smote_target']-counts['positives'],
        smote_multiplier=config['smote_target']/counts['positives'],
        resampled_positive_fraction=config['smote_target']/(total-counts['positives']+config['smote_target']))
    print(f'preprocessing {arm}: {total:,} rows / {counts["positives"]} positives', flush=True)
    statistics = fit_column_statistics(raw)
    joblib.dump(statistics, target / 'preprocessing.joblib')
    X = np.lib.format.open_memmap(target / 'X.npy', mode='w+', dtype=np.float64, shape=raw.shape)
    transform_blocks(raw, X, statistics)
    del raw, X
    table = pd.read_pickle(work / 'validation_features.pkl')
    raw_validation = table[columns].to_numpy(dtype=np.float64)
    V = np.lib.format.open_memmap(target / 'V.npy', mode='w+', dtype=np.float64,
                                  shape=(validation_rows, len(columns)))
    transform_blocks(raw_validation, V, statistics)
    del table, raw_validation, V
    complete.write_text(json.dumps(dict(feature_hashes=signature['hashes'], columns=columns,
        population=counts, preprocessing='Train-arm-only median imputation and standard scaling, column-wise float64'), indent=2))
    return target, counts
