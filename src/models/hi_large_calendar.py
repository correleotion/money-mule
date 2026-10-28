"""Frozen one-versus-four training-snapshot experiment; validation only."""
from pathlib import Path
import argparse
import json
from time import perf_counter

import joblib

import numpy as np
import pandas as pd
import yaml

from src.evaluation.baselines import random_baseline, rule_baseline
from src.evaluation.metrics import ranking_metrics
from src.evaluation.uncertainty import paired_bootstrap
from src.models.preprocessing import FEATURE_SETS
from src.models.tree_baselines import make_model
from src.models.calendar_training import prepare_arm, smote_to_disk, verify_runtime
from src.models.hi_large_september import markdown, digest
from src.evaluation.sparse_ranking import sparse_ranking_metrics

OUT = Path('data/processed/hi_large_calendar')
WORK = Path('data/interim/hi_large_calendar')
CONFIG = Path('configs/hi_large_calendar.yml')
REPORT = Path('reports/hi_large_calendar.md')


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
    stacked = pd.concat([tables[name].assign(snapshot=name) for name in names], ignore_index=True)
    if stacked.groupby('account_id').label.nunique().gt(1).any():
        raise ValueError('Conflicting labels across training snapshots')
    return stacked


def load_run():
    config = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    validate_design(config)
    OUT.mkdir(parents=True, exist_ok=True)
    verify_runtime(OUT)
    frozen = OUT / 'frozen_config.yml'
    if frozen.exists() and yaml.safe_load(frozen.read_text()) != config:
        raise ValueError('Frozen calendar config differs; refusing to overwrite experiment')
    if not frozen.exists():
        frozen.write_bytes(CONFIG.read_bytes())
    complete = json.loads((OUT / 'features_complete.json').read_text())
    if complete['config_sha256'] != digest(CONFIG):
        raise ValueError('Features do not match frozen config')
    for name, expected in complete['hashes'].items():
        if digest(WORK / f'{name}_features.pkl') != expected:
            raise ValueError(f'Feature table changed: {name}')
    validation = pd.read_pickle(WORK / 'validation_features.pkl')
    assert validation.account_id.is_unique and set(validation.label) == {0, 1}
    return config, validation


def checkpoint_score(config, arm, seed, validation, permutation_seed=None):
    columns = FEATURE_SETS[config['feature_set']]
    inputs, population = prepare_arm(config, arm, WORK, OUT, columns)
    key = f'{arm}_{seed}' if permutation_seed is None else f'shuffle_{permutation_seed}'
    checkpoint = OUT / 'seed_scores'
    checkpoint.mkdir(exist_ok=True)
    path = checkpoint / f'{key}.npz'
    metadata_path = checkpoint / f'{key}.json'
    signature = dict(config_sha256=digest(CONFIG), input_sha256=digest(inputs / 'complete.json'),
        preprocessing_sha256=digest(inputs / 'preprocessing.joblib'),
        training_code_sha256=digest('src/models/calendar_training.py'), seed=seed, permutation_seed=permutation_seed)
    signature['runtime_versions'] = verify_runtime(OUT)
    if metadata_path.exists():
        saved = json.loads(metadata_path.read_text())
        if saved['signature'] != signature or saved['score_sha256'] != digest(path):
            raise ValueError('Model/score checkpoint no longer matches frozen inputs')
        with np.load(path, allow_pickle=False) as scores:
            np.testing.assert_array_equal(scores['account_ids'], validation.account_id)
            np.testing.assert_array_equal(scores['y'], validation.label)
            return scores['score'], population
    X = np.load(inputs / 'X.npy', mmap_mode='r')
    y = np.load(inputs / 'y.npy', mmap_mode='r')
    V = np.load(inputs / 'V.npy', mmap_mode='r')
    if permutation_seed is not None:
        y = np.random.default_rng(permutation_seed).permutation(y)
    started = perf_counter()
    print(f'fit {key}: {len(y):,} original rows / {int(y.sum())} positives', flush=True)
    sx, sy = smote_to_disk(X, y, config['smote_target'], seed, inputs / 'resampled.npy')
    model = make_model('random_forest', config, seed, 1)
    # Parallelism changes allocation/throughput only, not trees, rows or seeds.
    jobs = 4
    try:
        import psutil
        if psutil.virtual_memory().available >= 2_000_000_000:
            jobs = min(8, psutil.cpu_count() or 4)
    except ImportError:
        pass
    model.set_params(n_jobs=jobs)
    model.fit(sx, sy)
    score = model.predict_proba(V)[:, 1]
    models = WORK / 'models'
    models.mkdir(exist_ok=True)
    joblib.dump(model, models / f'{key}.joblib')
    temporary = checkpoint / f'{key}.tmp.npz'
    np.savez_compressed(temporary, account_ids=validation.account_id.to_numpy(dtype=str),
        y=validation.label.to_numpy(dtype=np.int8), score=score)
    temporary.replace(path)
    metadata_path.write_text(json.dumps(dict(signature=signature, score_sha256=digest(path),
        seconds=perf_counter()-started, original_rows=len(y), resampled_rows=len(sy),
        original_positives=int(y.sum()), resampled_positives=int(sy.sum()), n_jobs=jobs), indent=2))
    print(f'completed {key}: AP={ranking_metrics(validation.label, score)["pr_auc_ap"]:.8f}', flush=True)
    return score, population


def evaluate(config, validation):
    if (OUT / 'metadata.json').exists():
        metadata = json.loads((OUT / 'metadata.json').read_text())
        if metadata['scores_sha256'] != digest(OUT / 'validation_scores.npz'):
            raise ValueError('Completed validation scores changed')
        print('Completed validation scores retained; no refitting', flush=True)
        return
    yv = validation.label.to_numpy()
    sparse = (validation.inbound_txn_count + validation.outbound_txn_count).le(
        config['sparse_max_external_transactions']).to_numpy()
    counts = []
    baseline_path = OUT / 'baseline_metrics.csv'
    if baseline_path.exists():
        metrics = pd.read_csv(baseline_path).to_dict('records')
    else:
        metrics = [dict(model='rule_B', seed=-1, **sparse_ranking_metrics(
                        yv, validation.unique_all_counterparties.to_numpy(), sparse)),
                   dict(model='random', seed=0, **random_baseline(yv, config['random_repeats'], 0))]
        pd.DataFrame(metrics).to_csv(baseline_path, index=False)
    scores = dict(account_ids=validation.account_id.to_numpy(dtype=str), y=yv,
        counts=(validation.inbound_txn_count + validation.outbound_txn_count).to_numpy(),
        rule_B=validation.unique_all_counterparties.to_numpy())
    for arm in ['single', 'four']:
        for seed in config['seeds']:
            score, population = checkpoint_score(config, arm, seed, validation)
            scores[f'{arm}_{seed}'] = score
            metrics.append(dict(model=arm, seed=seed, **sparse_ranking_metrics(yv, score, sparse)))
            pd.DataFrame(metrics).to_csv(OUT / 'validation_metrics.csv', index=False)
        counts.append(population)
        scores[f'{arm}_mean'] = np.mean([scores[f'{arm}_{seed}'] for seed in config['seeds']], axis=0)
        metrics.append(dict(model=f'{arm}_mean', seed=-1, **sparse_ranking_metrics(yv, scores[f'{arm}_mean'], sparse)))
    np.savez_compressed(OUT / 'validation_scores.npz', **scores)
    pd.DataFrame(metrics).to_csv(OUT / 'validation_metrics.csv', index=False)
    pd.DataFrame(counts).to_csv(OUT / 'training_population.csv', index=False)
    (OUT / 'metadata.json').write_text(json.dumps(dict(config=config, test_evaluated=False,
        runtime_versions=verify_runtime(OUT),
        test_features_built=False, test_label_counts_inspected=False,
        validation_rows=len(yv), validation_positives=int(yv.sum()),
        feature_count=len(FEATURE_SETS[config['feature_set']]), training_population=counts,
        scores_sha256=digest(OUT / 'validation_scores.npz'),
        preprocessing='Train-arm-only median and scaling, float64 disk-backed arrays',
        resampling='SMOTE uses all original rows plus exact class-1 synthetic points; no negative subsampling'), indent=2))


def diagnostics(config, validation):
    metadata = json.loads((OUT / 'metadata.json').read_text())
    if metadata['scores_sha256'] != digest(OUT / 'validation_scores.npz'):
        raise ValueError('Completed scores changed')
    with np.load(OUT / 'validation_scores.npz', allow_pickle=False) as saved:
        scores = {name: saved[name] for name in saved.files}
    np.testing.assert_array_equal(scores['account_ids'], validation.account_id)
    np.testing.assert_array_equal(scores['y'], validation.label)
    yv = scores['y']
    score_sets = {name: scores[name] for name in ['single_mean', 'four_mean', 'rule_B']}
    required = ['bootstrap_comparison.csv', 'bootstrap_draws.csv', 'bootstrap_intervals.csv', 'bootstrap_vs_ruleB.csv']
    if not all((OUT / name).exists() for name in required):
        print('bootstrap: 500 paired class-stratified draws', flush=True)
        draws, intervals, differences = paired_bootstrap(yv, score_sets, reference='single_mean')
        draws.to_csv(OUT / 'bootstrap_draws.csv', index=False)
        intervals.to_csv(OUT / 'bootstrap_intervals.csv', index=False)
        differences.to_csv(OUT / 'bootstrap_comparison.csv', index=False)
        indexed = {name: draws.loc[draws.variant.eq(name)].set_index('repeat') for name in score_sets}
        rows = []
        for metric in intervals.metric.unique():
            delta = indexed['four_mean'][metric] - indexed['rule_B'][metric]
            rows.append(dict(variant='four_mean', reference='rule_B', metric=metric,
                estimate=ranking_metrics(yv, scores['four_mean'])[metric] - ranking_metrics(yv, scores['rule_B'])[metric],
                lower_95=delta.quantile(.025), upper_95=delta.quantile(.975)))
        pd.DataFrame(rows).to_csv(OUT / 'bootstrap_vs_ruleB.csv', index=False)
    rows = []
    for permutation_seed in range(1001, 1006):
        score, _ = checkpoint_score(config, 'four', 42, validation, permutation_seed)
        rows.append(dict(permutation_seed=permutation_seed, model_seed=42, **ranking_metrics(yv, score)))
        pd.DataFrame(rows).to_csv(OUT / 'label_shuffle_metrics.csv', index=False)
    (OUT / 'diagnostics_metadata.json').write_text(json.dumps(dict(bootstrap_repeats=500,
        shuffle_repeats=5, test_evaluated=False, scores_sha256=metadata['scores_sha256']), indent=2))


def run(stage):
    config, validation = load_run()
    started = perf_counter()
    if stage in ['all', 'evaluate']:
        evaluate(config, validation)
    if stage in ['all', 'diagnostics']:
        diagnostics(config, validation)
    report()
    timing = OUT / 'stage_timings.csv'
    pd.DataFrame([dict(stage=stage, seconds=perf_counter()-started)]).to_csv(
        timing, mode='a', header=not timing.exists(), index=False)


def export_evidence():
    """Share aggregate evidence without raw rows, feature tables or model binaries."""
    metadata = json.loads((OUT / 'metadata.json').read_text())
    if any(metadata[key] for key in ['test_evaluated', 'test_features_built', 'test_label_counts_inspected']):
        raise ValueError('Validation-only evidence cannot claim an untouched reserved test')
    if list(WORK.glob('*test*features*')):
        raise ValueError('Unexpected test feature artifact in validation-only workspace')
    destination = REPORT.parent / 'hi_large_calendar_evidence'
    destination.mkdir(parents=True, exist_ok=True)
    names = ['frozen_config.yml', 'runtime_versions.json', 'metadata.json',
             'diagnostics_metadata.json', 'verification_real_scores.json',
             'population_summary.csv', 'training_population.csv',
             'validation_metrics.csv', 'bootstrap_draws.csv', 'bootstrap_intervals.csv',
             'bootstrap_comparison.csv', 'bootstrap_vs_ruleB.csv', 'label_shuffle_metrics.csv']
    for name in names:
        if (OUT / name).exists():
            (destination / name).write_text(
                (OUT / name).read_text(encoding='utf-8'), encoding='utf-8', newline='\n')
    checkpoints = {path.stem: json.loads(path.read_text()) for path in sorted((OUT / 'seed_scores').glob('*.json'))}
    (destination / 'fit_checkpoints.json').write_text(json.dumps(checkpoints, indent=2), encoding='utf-8', newline='\n')
    feature_metadata = json.loads((OUT / 'features_complete.json').read_text())
    provenance = dict(config_sha256=digest(CONFIG), feature_table_hashes=feature_metadata['hashes'],
        diagnostics_complete=(OUT / 'diagnostics_metadata.json').exists(),
        validation_scores_sha256=digest(OUT / 'validation_scores.npz'),
        reserved_test_features_built=False, reserved_test_label_counts_inspected=False,
        reserved_test_evaluated=False)
    prepared = WORK / 'prepared/prepared.json'
    if prepared.exists():
        provenance['raw_source_sha256'] = json.loads(prepared.read_text())['raw_sha256']
    protected = OUT / 'protected_reference_hashes.json'
    if protected.exists():
        provenance['protected_reference_hashes'] = json.loads(protected.read_text())
    (destination / 'provenance.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8', newline='\n')
    manifest = {path.name: dict(bytes=path.stat().st_size, sha256=digest(path))
                for path in destination.iterdir() if path.is_file() and path.name != 'manifest.json'}
    (destination / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8', newline='\n')


def report():
    metrics = pd.read_csv(OUT / 'validation_metrics.csv')
    counts = pd.read_csv(OUT / 'training_population.csv')
    text = '# HI-Large calendar validation (Plan C)\n\n'
    text += 'Frozen October 20 protocol, executed after September Plan B. One versus four training snapshots; '
    text += 'common October 10, 2022 validation label day. Reserved November 4 test: no feature table, '
    text += 'label counts or model scores computed. Original Small, September B and August results retained.\n\n'
    text += 'Train labels Sep 5/12/19/26; validation observation Oct 5-8, label Oct 10. '
    text += 'Option B/E with ambiguity exclusion; 67 features, first-train-only FX, '
    text += 'train-arm-only median/scaling, SMOTE target 2,250, RF 300 trees / leaf 5 / sqrt, seeds 42/43/44. '
    text += 'All eligible negatives retained. Disk-backed allocation and bounded RF concurrency (up to eight jobs, four when memory is low) limit memory without changing the recipe.\n\n'
    population = OUT / 'population_summary.csv'
    if population.exists():
        text += '## Snapshot populations and exclusions\n\n' + markdown(pd.read_csv(population)) + '\n\n'
    text += '## Training arms\n\n' + markdown(counts) + '\n\n'
    text += 'Repeated accounts are account-time observations, not independent new accounts.\n\n'
    displayed = ['model', 'seed', 'pr_auc_ap', 'hits_at_25', 'hits_at_50', 'hits_at_100',
                 'precision_at_100', 'recall_at_100', 'lift_at_100',
                 'sparse_true_positives_at_100', 'sparse_false_positives_at_100']
    text += '## Common validation results\n\n'
    text += 'The _mean rows evaluate seed-averaged scores, not the arithmetic mean of per-seed AP values.\n\n'
    text += markdown(metrics[[c for c in displayed if c in metrics]]) + '\n\n'
    comparison = OUT / 'bootstrap_comparison.csv'
    if comparison.exists():
        differences = pd.read_csv(comparison)
        row = differences.loc[differences.variant.eq('four_mean') & differences.metric.eq('pr_auc_ap')].iloc[0]
        by_seed = metrics.loc[metrics.model.isin(['single', 'four'])].pivot(index='seed', columns='model', values='pr_auc_ap')
        every_seed = bool((by_seed['four'] > by_seed['single']).all())
        passed = row.lower_95 > 0 and every_seed
        text += f'Primary AP delta (four minus one): {row.estimate:.8f}; conditional 95% CI [{row.lower_95:.8f}, {row.upper_95:.8f}]. '
        text += f'AP improves in every seed: {every_seed}. Frozen improvement criterion: {"met" if passed else "not met"}. '
        if not passed:
            text += 'No AP gain claim under the frozen rule. '
        text += '\n\n' + markdown(differences.loc[differences.variant.eq('four_mean')]) + '\n\n'
        text += 'Four-snapshot arm versus Rule B:\n\n' + markdown(pd.read_csv(OUT / 'bootstrap_vs_ruleB.csv')) + '\n\n'
    shuffled = OUT / 'label_shuffle_metrics.csv'
    if shuffled.exists():
        draws = pd.read_csv(shuffled)
        actual = float(metrics.loc[metrics.model.eq('four') & metrics.seed.eq(42), 'pr_auc_ap'].iloc[0])
        text += '## Train-label permutation diagnostic\n\n' + markdown(draws[
            ['permutation_seed', 'model_seed', 'pr_auc_ap', 'hits_at_100', 'recall_at_100']]) + '\n\n'
        text += f'Actual seed-42 AP {actual:.8f} exceeds {int((actual > draws.pr_auc_ap).sum())}/{len(draws)} shuffle APs. '
        text += 'Five shuffles are a negative control, not a formal significance test or proof of no leakage.\n\n'
    text += '## Interpretation limits\n\n'
    text += 'The controlled comparison adds training snapshots; it does not isolate positive count from repeated accounts, '
    text += 'negative count or temporal coverage. Holding the absolute SMOTE target at 2,250 also changes the oversampling multiplier '
    text += 'and resampled class proportion between arms; these are reported with the training populations. '
    text += 'Sparse here means <=4 external observation transactions, as frozen for C; '
    text += 'B uses <=3 and a different validation period. Do not infer gains by comparing B and C AP directly. '
    text += 'Conditional class-stratified account bootstrap fixes models and class counts, omitting training/selection uncertainty '
    text += 'and time/network dependence. Proxy negatives use full-period pattern membership. Scores are synthetic proxy rankings, '
    text += 'not calibrated real-world risk probabilities. Ambiguous/unlabeled accounts are outside the evaluation population. '
    text += 'The signed 40-attempt human audit is reports/hi_large_human_audit_sample.csv; the original ZIP checklist remains unsigned. '
    text += 'This experiment does not establish Large Dataset Gate 10/10. November test remains reserved pending a separate decision.\n'
    text += '\nAggregate metrics, bootstrap draws/intervals, fit checkpoints and provenance are exported to '
    text += '`reports/hi_large_calendar_evidence/` for review without refitting. No raw transactions, feature tables, '
    text += 'model binaries or full account score vectors are included in that small evidence bundle.\n'
    text = '\n'.join(line.rstrip() for line in text.splitlines()) + '\n'
    (OUT / 'README.md').write_text(text, encoding='utf-8', newline='\n')
    REPORT.write_text(text, encoding='utf-8', newline='\n')
    export_evidence()
    print(text, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=['all', 'evaluate', 'diagnostics', 'report'], default='all')
    args = parser.parse_args()
    report() if args.stage == 'report' else run(args.stage)
