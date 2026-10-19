"""Frozen one-versus-four training-snapshot experiment; validation only."""
from pathlib import Path
import argparse
import json
import shutil

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import yaml

from src.evaluation.baselines import random_baseline, rule_baseline
from src.evaluation.metrics import ranking_metrics
from src.evaluation.uncertainty import paired_bootstrap
from src.models.preprocessing import FEATURE_SETS
from src.models.train import resample_training
from src.models.tree_baselines import make_model

OUT = Path('data/processed/hi_large_calendar')
WORK = Path('data/interim/hi_large_calendar')
CONFIG = Path('configs/hi_large_calendar.yml')


def validate_design(config):
    snapshots = config['snapshots']
    assert set(snapshots) == set(config['train_names']) | {'validation'}
    for snapshot in snapshots.values():
        start, end, label, finish = [pd.Timestamp(snapshot[k]) for k in
            ['observation_start', 'observation_end', 'label_start', 'label_end']]
        assert end - start == pd.Timedelta(days=4) - pd.Timedelta(seconds=1)
        assert label - end == pd.Timedelta(days=1, seconds=1)
        assert finish - label == pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    validation = snapshots['validation']
    assert all(pd.Timestamp(snapshots[name]['label_end']) < pd.Timestamp(validation['observation_start'])
               for name in config['train_names'])
    assert pd.Timestamp(validation['label_end']) < pd.Timestamp(config['reserved_test']['observation_start'])
    assert pd.Timestamp(config['reserved_test']['label_end']) < pd.Timestamp('2022-11-06')


def stack_training(tables, names):
    for name in names:
        table = tables[name]
        assert not table.empty and table.account_id.is_unique
        assert table.label.isin([0, 1]).all()
    return pd.concat([tables[name].assign(snapshot=name) for name in names], ignore_index=True)


def run(stage):
    config = yaml.safe_load(CONFIG.read_text())
    validate_design(config)
    OUT.mkdir(parents=True, exist_ok=True)
    frozen = OUT / 'frozen_config.yml'
    if frozen.exists() and yaml.safe_load(frozen.read_text()) != config:
        raise ValueError('Frozen calendar config differs; refusing to overwrite experiment')
    shutil.copyfile(CONFIG, frozen)
    tables = {name: pd.read_pickle(WORK / f'{name}_features.pkl') for name in config['snapshots']}
    validation = tables['validation']
    assert validation.account_id.is_unique
    yv = validation.label.to_numpy()
    columns = FEATURE_SETS[config['feature_set']]
    arms = {'single': ['train'], 'four': config['train_names']}
    if stage in ['all', 'evaluate']:
        if (OUT / 'metadata.json').exists():
            raise ValueError('Completed calendar scores exist; use diagnostics/report rather than refitting')
        counts = []
        metrics = [dict(model='rule_B', seed=-1, **rule_baseline(validation, 'unique_all_counterparties')),
                   dict(model='random', seed=0, **random_baseline(yv, config['random_repeats'], 0))]
        scores = {'account_ids': validation.account_id.to_numpy(dtype=str), 'y': yv,
                  'rule_B': validation.unique_all_counterparties.to_numpy()}
        for arm, names in arms.items():
            train = stack_training(tables, names)
            y = train.label.to_numpy()
            counts.append(dict(arm=arm, rows=len(train), positives=int(y.sum()),
                unique_accounts=train.account_id.nunique(),
                unique_positive_accounts=train.loc[train.label.eq(1), 'account_id'].nunique(),
                repeated_account_rows=int(train.account_id.duplicated().sum())))
            if not 5 < y.sum() < config['smote_target']:
                raise ValueError('Positive count incompatible with frozen SMOTE; no automatic adjustment')
            preprocess = make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True), StandardScaler())
            X = preprocess.fit_transform(train[columns])
            V = preprocess.transform(validation[columns])
            assert np.isfinite(X).all() and np.isfinite(V).all()
            for seed in config['seeds']:
                print(f'{arm}: {len(train):,} rows/{int(y.sum())} positives; seed {seed}', flush=True)
                sx, sy = resample_training(X, y, 'smote', config['smote_target'], seed)
                model = make_model('random_forest', config, seed, 1).fit(sx, sy)
                score = model.predict_proba(V)[:, 1]
                scores[f'{arm}_{seed}'] = score
                metrics.append(dict(model=arm, seed=seed, **ranking_metrics(yv, score)))
                pd.DataFrame(metrics).to_csv(OUT / 'validation_metrics.csv', index=False)
                np.savez_compressed(OUT / 'validation_scores.partial.npz', **scores)
                del model, sx, sy
            scores[f'{arm}_mean'] = np.mean([scores[f'{arm}_{s}'] for s in config['seeds']], axis=0)
            metrics.append(dict(model=f'{arm}_mean', seed=-1, **ranking_metrics(yv, scores[f'{arm}_mean'])))
            del train, X, V
        np.savez_compressed(OUT / 'validation_scores.npz', **scores)
        pd.DataFrame(metrics).to_csv(OUT / 'validation_metrics.csv', index=False)
        pd.DataFrame(counts).to_csv(OUT / 'training_population.csv', index=False)
        for name in ['population_summary.csv', 'excluded_ambiguous_accounts.csv', 'train_fx_rates.csv']:
            if (OUT / name).exists():
                continue
            if (WORK / name).exists():
                shutil.copyfile(WORK / name, OUT / name)
        (OUT / 'metadata.json').write_text(json.dumps(dict(config=config, test_evaluated=False,
            validation_rows=len(validation), validation_positives=int(yv.sum()),
            feature_count=len(columns), training_population=counts), indent=2))
    if stage in ['all', 'diagnostics']:
        with np.load(OUT / 'validation_scores.npz', allow_pickle=False) as saved:
            scores = {name: saved[name] for name in saved.files}
        score_sets = {name: scores[name] for name in ['single_mean', 'four_mean', 'rule_B']}
        if not (OUT / 'bootstrap_comparison.csv').exists():
            print('bootstrap: 500 paired class-stratified draws', flush=True)
            draws, intervals, differences = paired_bootstrap(yv, score_sets, reference='single_mean')
            draws.to_csv(OUT / 'bootstrap_draws.csv', index=False)
            intervals.to_csv(OUT / 'bootstrap_intervals.csv', index=False)
            differences.to_csv(OUT / 'bootstrap_comparison.csv', index=False)
            rows = []
            indexed = {name: draws.loc[draws.variant.eq(name)].set_index('repeat') for name in score_sets}
            for metric in intervals.metric.unique():
                delta = indexed['four_mean'][metric] - indexed['rule_B'][metric]
                rows.append(dict(variant='four_mean', reference='rule_B', metric=metric,
                    estimate=ranking_metrics(yv, scores['four_mean'])[metric] - ranking_metrics(yv, scores['rule_B'])[metric],
                    lower_95=delta.quantile(.025), upper_95=delta.quantile(.975)))
            pd.DataFrame(rows).to_csv(OUT / 'bootstrap_vs_ruleB.csv', index=False)
        train = stack_training(tables, arms['four'])
        preprocess = make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True), StandardScaler())
        X = preprocess.fit_transform(train[columns])
        V = preprocess.transform(validation[columns])
        y = train.label.to_numpy()
        path = OUT / 'label_shuffle_metrics.csv'
        rows = pd.read_csv(path).to_dict('records') if path.exists() else []
        for permutation_seed in range(1001, 1006):
            if any(row['permutation_seed'] == permutation_seed for row in rows):
                continue
            print(f'label shuffle: {permutation_seed}', flush=True)
            permuted = np.random.default_rng(permutation_seed).permutation(y)
            sx, sy = resample_training(X, permuted, 'smote', config['smote_target'], 42)
            model = make_model('random_forest', config, 42, 1).fit(sx, sy)
            score = model.predict_proba(V)[:, 1]
            rows.append(dict(permutation_seed=permutation_seed, model_seed=42, **ranking_metrics(yv, score)))
            pd.DataFrame(rows).to_csv(path, index=False)
            del model, sx, sy
        (OUT / 'diagnostics_metadata.json').write_text(json.dumps(dict(bootstrap_repeats=500,
            shuffle_repeats=5, test_evaluated=False), indent=2))
    report()


def report():
    metrics = pd.read_csv(OUT / 'validation_metrics.csv')
    counts = pd.read_csv(OUT / 'training_population.csv')
    text = '# HI-Large calendar validation\n\nFact: frozen one-versus-four training snapshots, same October 10 validation label day. Reserved November 4 test untouched.\n\n'
    text += counts.to_markdown(index=False) + '\n\n' + metrics.to_markdown(index=False) + '\n\n'
    comparison = OUT / 'bootstrap_comparison.csv'
    if comparison.exists():
        differences = pd.read_csv(comparison)
        row = differences.loc[differences.variant.eq('four_mean') & differences.metric.eq('pr_auc_ap')].iloc[0]
        by_seed = metrics.loc[metrics.model.isin(['single', 'four'])].pivot(index='seed', columns='model', values='pr_auc_ap')
        passed = row.lower_95 > 0 and (by_seed['four'] > by_seed['single']).all()
        text += f'Analysis: conditional AP improvement criterion {"met" if passed else "not met"}. AP delta {row.estimate:.8g}; 95% CI [{row.lower_95:.8g}, {row.upper_95:.8g}].\n\n'
        text += differences.to_markdown(index=False) + '\n\n'
    text += 'Limits: repeated accounts across training dates are account-time rows, not independent new people. Conditional bootstrap fixes models and class counts; time/network dependence and training uncertainty are not captured. Label shuffles are a sanity check, not proof of no leakage. Scores are synthetic proxy ranking, not calibrated risk probabilities. Original 40-attempt human audit remains unsigned in hi_large_experiment/human_audit.\n'
    (OUT / 'README.md').write_text(text)
    Path('reports/hi_large_calendar.md').write_text(text)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=['all', 'evaluate', 'diagnostics', 'report'], default='all')
    args = parser.parse_args()
    report() if args.stage == 'report' else run(args.stage)
