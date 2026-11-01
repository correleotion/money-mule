"""Validation-only RF/SMOTE ablation of sparse-account feature reliability."""
import argparse
import json
from pathlib import Path
from time import perf_counter

import joblib
import imblearn
import numpy as np
import pandas as pd
import sklearn
import yaml
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.evaluation.sparse_ranking import sparse_ranking_metrics, paired_sparse_bootstrap
from src.models.preprocessing import FEATURE_SETS
from src.models.rf_sparse_balance import raw_window_counts, assess_candidate, _hash
from src.models.train import load_inputs, resample_training
from src.models.tree_baselines import make_model

MASK_COLUMNS = [c for c in FEATURE_SETS['transaction_temporal_behavior']
                if c.startswith('format_share_')] + [
                    'new_counterparty_rate', 'mean_inter_arrival',
                    'median_inter_arrival', 'min_inter_arrival']
GAP_COLUMNS = ['mean_inter_arrival', 'median_inter_arrival', 'min_inter_arrival']
VARIANTS = ('original', 'masked', 'masked_indicator', 'gap_shrunk')
GAP_PRIOR_STRENGTH = 5  # fixed before any result; not tuned


def shrink_gaps(values, counts, prior):
    """Shrink log1p gaps toward the train prior by evidence n = transactions - 1."""
    n = np.clip(np.asarray(counts, dtype=float) - 1, 0, None)
    for column in GAP_COLUMNS:
        logged = np.log1p(values[column].to_numpy(dtype=float))
        observed = np.where(np.isfinite(logged), logged, 0.)
        n_valid = np.where(np.isfinite(logged), n, 0.)
        values[column] = ((n_valid * observed + GAP_PRIOR_STRENGTH * prior[column])
                          / (n_valid + GAP_PRIOR_STRENGTH))
    return values


def reliability_features(table, counts, variant, threshold=3, prior=None):
    """Copy observation-only features; never remove rows or use labels/IDs."""
    if variant not in VARIANTS:
        raise ValueError('Unknown reliability variant')
    counts = np.asarray(counts, dtype=float)
    if (counts.shape != (len(table),) or not np.isfinite(counts).all()
            or (counts < 0).any() or (counts != np.floor(counts)).any()):
        raise ValueError('Invalid transaction counts')
    values = table[FEATURE_SETS['transaction_temporal_behavior']].apply(pd.to_numeric).copy()
    if np.isinf(values.to_numpy(dtype=float)).any():
        raise ValueError('Infinite feature values')
    sparse = counts <= threshold
    if variant == 'gap_shrunk':
        return shrink_gaps(values, counts, prior)
    if variant in ('masked', 'masked_indicator'):
        values.loc[sparse, MASK_COLUMNS] = np.nan
    if variant == 'masked_indicator':
        values['sparse_account_indicator'] = sparse.astype(float)
    return values


def prepare_variant(tables, counts, variant, threshold=3):
    """Fit medians/scaling on train; validation contributes no fitted statistics."""
    prior = None
    if variant == 'gap_shrunk':  # train-only prior; validation contributes nothing
        prior = {c: float(np.nanmedian(np.log1p(pd.to_numeric(tables['train'][c]))))
                 for c in GAP_COLUMNS}
    values = {s: reliability_features(tables[s], counts[s], variant, threshold, prior)
              for s in ('train', 'validation')}
    pipeline = make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True),
                             StandardScaler())
    pipeline.fit(values['train'])
    transformed = {s: pipeline.transform(v) for s, v in values.items()}
    if any(not np.isfinite(X).all() for X in transformed.values()):
        raise ValueError('Nonfinite prepared inputs')
    return pipeline, transformed, values['train'].columns.tolist()


def run(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding='utf-8'))
    if config['feature_set'] != 'transaction_temporal_behavior':
        raise ValueError('This experiment requires E3 features')
    if (config['variants'][0] != 'original' or not set(config['variants']) <= set(VARIANTS)
            or 100 not in config['capacity_k_values']):
        raise ValueError('Expected original first, predeclared variants only, K=100')
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    inputs, tables, counts, hashes = {}, {}, {}, {}
    for split in ('train', 'validation'):
        inputs[split] = load_inputs(input_dir, split, config['feature_set'])
        path = Path(input_dir) / f'HI-Small_{split}_all_features.csv'
        columns = ['account_id', 'label'] + FEATURE_SETS[config['feature_set']]
        table = pd.read_csv(path, usecols=columns, dtype={'account_id': str})
        counts[split] = raw_window_counts(input_dir, split, inputs[split])
        tables[split] = table.set_index('account_id').loc[inputs[split]['account_ids']].reset_index()
        hashes[path.name] = _hash(path)
        npz_path = Path(input_dir) / f"HI-Small_{split}_{config['feature_set']}_model_inputs.npz"
        hashes[npz_path.name] = _hash(npz_path)
    y = inputs['validation']['y']
    sparse = counts['validation'] <= config['sparse_max_transactions']
    pd.DataFrame([{'split': s, 'rows': len(counts[s]), 'positives': int(inputs[s]['y'].sum()),
                   'sparse_positives': int(((counts[s] <= config['sparse_max_transactions']) & (inputs[s]['y'] == 1)).sum()),
                   'sparse_negatives': int(((counts[s] <= config['sparse_max_transactions']) & (inputs[s]['y'] == 0)).sum())}
                  for s in inputs]).to_csv(out / 'population.csv', index=False)
    rows, averages = [], {}
    for variant in config['variants']:
        pipeline, matrices, names = prepare_variant(tables, counts, variant, config['sparse_max_transactions'])
        if variant == 'original':
            for split in inputs:
                np.testing.assert_allclose(matrices[split], inputs[split]['X'], rtol=1e-10, atol=1e-10,
                                           err_msg='Raw CSV preprocessing must reproduce saved baseline inputs')
        joblib.dump(pipeline, out / f'{variant}_preprocessing.joblib')
        per_seed = []
        for seed in config['seeds']:
            started = perf_counter()
            X, train_y = resample_training(matrices['train'], inputs['train']['y'], 'smote',
                config['smote_target_positive_count'], seed, config['smote_k_neighbors'])
            model = make_model('random_forest', config, seed, 1).fit(X, train_y)
            scores = model.predict_proba(matrices['validation'])[:, 1]
            per_seed.append(scores)
            row = {'arm': variant, 'seed': seed, 'features': len(names), 'train_rows': len(train_y),
                   'train_positives': int(train_y.sum()), 'seconds': round(perf_counter() - started, 3),
                   **sparse_ranking_metrics(y, scores, sparse, config['capacity_k_values'])}
            rows.append(row)
            pd.DataFrame(rows).to_csv(out / 'per_seed_metrics.csv', index=False)
            print(f"{variant} seed={seed}: AP={row['pr_auc_ap']:.6f}, hits100={row['hits_at_100']:g}, sparseFP100={row['sparse_false_positives_at_100']:g}", flush=True)
            del model, X, train_y
        averages[variant] = np.mean(per_seed, axis=0)
        np.savez_compressed(out / f'{variant}_scores.npz', account_ids=inputs['validation']['account_ids'],
                            y=y, window_transaction_counts=counts['validation'],
                            seeds=np.asarray(config['seeds']), per_seed_scores=np.asarray(per_seed),
                            mean_scores=averages[variant], feature_names=np.asarray(names))
    metrics = {a: sparse_ranking_metrics(y, s, sparse, config['capacity_k_values']) for a, s in averages.items()}
    result = pd.DataFrame([{'arm': a, **m} for a, m in metrics.items()])
    result.to_csv(out / 'seed_averaged_metrics.csv', index=False)
    pd.DataFrame({'account_id': inputs['validation']['account_ids'], 'label': y,
                  'window_transactions': counts['validation'], **averages}).to_csv(out / 'validation_scores.csv', index=False)
    print('Fitting complete; calculating paired validation bootstrap...', flush=True)
    draws, intervals, differences = paired_sparse_bootstrap(y, averages, sparse,
        config['bootstrap_repeats'], config['bootstrap_seed'], config['capacity_k_values'], reference='original')
    for name, frame in [('bootstrap_draws', draws), ('bootstrap_intervals', intervals), ('paired_differences', differences)]:
        frame.to_csv(out / f'{name}.csv', index=False)
    seeds = pd.DataFrame(rows).pivot(index='seed', columns='arm', values='pr_auc_ap')
    gates = []
    for arm in config['variants'][1:]:
        lower = differences[(differences.arm == arm) & (differences.metric == 'pr_auc_ap')].iloc[0].lower_95
        gates.append({'arm': arm, **assess_candidate(metrics[arm], metrics['original'], lower,
                                                     (seeds[arm] - seeds.original).tolist(), config)})
    pd.DataFrame(gates).to_csv(out / 'success_criteria.csv', index=False)
    metadata = {'config': config, 'masked_columns': MASK_COLUMNS, 'test_evaluated': False,
                'original_inputs_reproduced': True, 'input_hashes_sha256': hashes,
                'versions': {'sklearn': sklearn.__version__, 'imblearn': imblearn.__version__, 'numpy': np.__version__},
                'config_sha256': _hash(config_path),
                'source_sha256': _hash(__file__),
                'reference_reproduces_recorded_counts': bool(metrics['original']['hits_at_100'] == 12
                    and metrics['original']['sparse_false_positives_at_100'] == 57),
                'notes': ['Primary: masked vs original. Secondary: masked_indicator vs original.',
                    'Mask train and validation before train-only median imputation and scaling.',
                    'All arms use identical RF parameters, train population, SMOTE target and seeds.',
                    'SMOTE interpolates the indicator; synthetic indicator values may be fractional.',
                    'Paired bootstrap conditions on frozen scores; no training/selection or graph/time uncertainty.',
                    'Exploratory comparisons, no multiplicity adjustment. Test and production model unchanged.']}
    (out / 'metadata.json').write_text(json.dumps(metadata, indent=2), encoding='utf-8')
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', default='configs/rf_sparse_features.yml')
    parser.add_argument('--input-dir', default='data/processed')
    parser.add_argument('--output-dir', default='data/processed/rf_sparse_features')
    args = parser.parse_args()
    run(args.config, args.input_dir, args.output_dir)


if __name__ == '__main__':
    main()
