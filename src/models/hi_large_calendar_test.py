"""Evaluate frozen Calendar models on the authorized November holdout; never fit."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import datetime, timezone
import gc
import json
from pathlib import Path
import shutil
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
import yaml

from src.evaluation.baselines import random_baseline
from src.evaluation.metrics import ranking_metrics
from src.evaluation.sparse_ranking import sparse_ranking_metrics
from src.evaluation.uncertainty import paired_bootstrap
from src.models.calendar_training import transform_blocks, verify_runtime
from src.models.hi_large_calendar_data import digest, write_json
from src.models.hi_large_september import markdown
from src.models.preprocessing import FEATURE_SETS

SOURCE = Path('data/processed/hi_large_calendar')
SOURCE_WORK = Path('data/interim/hi_large_calendar')
OUT = Path('data/processed/hi_large_calendar_test')
WORK = Path('data/interim/hi_large_calendar_test')
REPORT = Path('reports/hi_large_calendar_test.md')
EVIDENCE = Path('reports/hi_large_calendar_test_evidence')
CONFIG = Path('configs/hi_large_calendar.yml')
PROTOCOL = Path('docs/hi_large_calendar_test_protocol.md')


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def coverage_decision(summary=None):
    path = OUT / 'coverage_decision.json'
    if not path.exists():
        raise ValueError('Positive exclusions require an explicit recorded coverage decision')
    decision = json.loads(path.read_text(encoding='utf-8'))
    if decision['protocol_sha256'] != digest(OUT / 'frozen_protocol.json'):
        raise ValueError('Coverage decision refers to a different frozen protocol')
    if decision['runner_after_sha256'] != digest(Path(__file__)):
        raise ValueError('Runner differs from the authorized coverage amendment')
    if decision['proceed_on_retained_cohort'] is not True:
        raise ValueError('Retained-cohort evaluation not authorized')
    if summary is not None:
        for key, expected in decision['population'].items():
            if int(summary[key]) != expected:
                raise ValueError(f'Coverage decision population changed: {key}')
        removed = pd.read_csv(OUT / 'excluded_snapshot_eligible_accounts.csv', dtype={'account_id': str})
        if sorted(removed.loc[removed.label.eq(1), 'account_id']) != decision['excluded_positive_ids']:
            raise ValueError('Excluded positive identities changed')
    return decision


def predict_blocks(model, values, block_rows=25000):
    if list(model.classes_) != [0, 1]:
        raise ValueError('Unexpected model classes')
    result = np.empty(len(values), dtype=np.float64)
    for start in range(0, len(values), block_rows):
        block = np.asarray(values[start:start + block_rows])
        if not np.isfinite(block).all():
            raise ValueError('Nonfinite model inputs')
        result[start:start + len(block)] = model.predict_proba(block)[:, 1]
    if not np.isfinite(result).all() or ((result < 0) | (result > 1)).any():
        raise ValueError('Invalid scores')
    return result


def compare_validation(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12)
    return float(np.max(np.abs(actual - expected)))


def freeze():
    """Freeze settings and model bytes before accessing the reserved test."""
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    config = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    if yaml.safe_load((SOURCE / 'frozen_config.yml').read_text()) != config:
        raise ValueError('Original Calendar config changed')
    runtime = verify_runtime(SOURCE)
    paths = [CONFIG, PROTOCOL, Path(__file__), SOURCE / 'metadata.json',
             SOURCE / 'validation_scores.npz', SOURCE / 'features_complete.json',
             SOURCE / 'runtime_versions.json', SOURCE / 'train_fx_rates.csv',
             SOURCE_WORK / 'qualification_cache.joblib',
             Path('data/raw/HI-Large_Patterns.txt')]
    for feature in ['transaction.py', 'temporal_behavior.py']:
        paths.append(Path('src/features') / feature)
    paths += [Path(p) for p in ['src/labels/snapshot.py', 'src/labels/build_proxy.py',
              'src/data/parse_patterns.py', 'src/data/currency.py',
              'src/models/calendar_training.py', 'src/evaluation/metrics.py',
              'src/models/hi_large_calendar_data.py', 'src/models/hi_large_september.py']]
    checks = []
    for arm in ['single', 'four']:
        inputs = SOURCE_WORK / f'inputs_{arm}'
        paths += [inputs / name for name in ['preprocessing.joblib', 'complete.json', 'V.npy']]
        for seed in config['seeds']:
            key = f'{arm}_{seed}'
            paths += [SOURCE_WORK / 'models' / f'{key}.joblib',
                      SOURCE / 'seed_scores' / f'{key}.json',
                      SOURCE / 'seed_scores' / f'{key}.npz']
            checks.append((arm, seed))
    hashes = {str(p): digest(p) for p in paths}
    feature_signature = json.loads((SOURCE / 'features_complete.json').read_text())['feature_signature']
    for path, expected in feature_signature.items():
        # Includes original config, feature code, labels, FX and preparation.
        if digest(path) != expected:
            raise ValueError(f'Original feature lineage changed: {path}')
    metadata = json.loads((SOURCE / 'metadata.json').read_text())
    if digest(SOURCE / 'validation_scores.npz') != metadata['scores_sha256']:
        raise ValueError('Original validation scores changed')
    extraction = {k: config[k] for k in ['dataset', 'transaction_bytes', 'partitions']}
    extraction['snapshots'] = {'test': config['reserved_test']}
    state = dict(config=config, hashes=hashes, runtime=runtime, extraction=extraction,
        primary='four_mean minus single_mean AP; 500 paired stratified account draws, seed 42',
        improvement_rule='lower 95% AP difference > 0 and all paired seeds improve')
    frozen = OUT / 'frozen_protocol.json'
    if frozen.exists():
        saved = json.loads(frozen.read_text())
        comparison = dict(state)
        runner_key = str(Path(__file__))
        if saved['hashes'].get(runner_key) != hashes[runner_key]:
            decision = coverage_decision()
            if saved['hashes'][runner_key] != decision['runner_before_sha256']:
                raise ValueError('Coverage amendment original runner mismatch')
            comparison['hashes'] = dict(hashes)
            comparison['hashes'][runner_key] = decision['runner_before_sha256']
        if any(saved[k] != comparison[k] for k in comparison):
            raise ValueError('Frozen test inputs changed; refusing checkpoint reuse')
    else:
        write_json(frozen, dict(**state, frozen_at_utc=utc_now(), authorization='User requested Calendar test in this conversation'))
    (OUT / 'extraction_config.yml').write_text(yaml.safe_dump(extraction), encoding='utf-8')
    verify_runtime(OUT)
    verification = OUT / 'validation_reproduction.json'
    if verification.exists():
        saved = json.loads(verification.read_text())
        if saved['frozen_protocol_sha256'] != digest(frozen):
            raise ValueError('Validation verification signature changed')
        print('All six frozen validation reproductions already verified', flush=True)
        return config
    rows = []
    for arm, seed in checks:
        key = f'{arm}_{seed}'
        checkpoint = json.loads((SOURCE / 'seed_scores' / f'{key}.json').read_text())
        if checkpoint['signature']['runtime_versions'] != runtime:
            raise ValueError('Model checkpoint runtime mismatch')
        inputs = SOURCE_WORK / f'inputs_{arm}'
        if digest(inputs / 'preprocessing.joblib') != checkpoint['signature']['preprocessing_sha256']:
            raise ValueError('Preprocessing does not match training checkpoint')
        if digest(inputs / 'complete.json') != checkpoint['signature']['input_sha256']:
            raise ValueError('Training input signature changed')
        score_path = SOURCE / 'seed_scores' / f'{key}.npz'
        if digest(score_path) != checkpoint['score_sha256']:
            raise ValueError('Seed validation scores changed')
        model = joblib.load(SOURCE_WORK / 'models' / f'{key}.joblib')
        if model.n_features_in_ != len(FEATURE_SETS[config['feature_set']]):
            raise ValueError('Model feature count differs from frozen design')
        for name, expected in config['random_forest'].items():
            if model.get_params()[name] != expected:
                raise ValueError(f'Model parameter differs: {key} {name}')
        if model.random_state != seed:
            raise ValueError('Model seed differs from frozen design')
        values = np.load(inputs / 'V.npy', mmap_mode='r')
        predicted = predict_blocks(model, values)
        with np.load(score_path, allow_pickle=False) as saved:
            with np.load(SOURCE / 'validation_scores.npz', allow_pickle=False) as combined:
                np.testing.assert_array_equal(saved['account_ids'], combined['account_ids'])
                np.testing.assert_array_equal(saved['y'], combined['y'])
                compare_validation(saved['score'], combined[key])
            error = compare_validation(predicted, saved['score'])
        rows.append(dict(model=key, max_absolute_error=error))
        print(f'Validation reproduction {key}: max error {error:.3g}', flush=True)
        del model, values, predicted
        gc.collect()
    write_json(verification, dict(frozen_protocol_sha256=digest(frozen), checked_at_utc=utc_now(), checks=rows))
    return config


def prepare(config):
    import src.models.hi_large_september as extractor
    reference = Path('data/processed/hi_large_experiment/20261019_031756_011235')
    manifest = json.loads((reference / 'manifest.json').read_text())
    extraction = yaml.safe_load((OUT / 'extraction_config.yml').read_text())
    original = extractor.OUT, extractor.PREP
    extractor.OUT, extractor.PREP = OUT, WORK / 'prepared'
    try:
        extractor.prepare(extraction, reference, manifest)
    finally:
        extractor.OUT, extractor.PREP = original
    cached = joblib.load(SOURCE_WORK / 'qualification_cache.joblib')
    expected = {p: digest(p) for p in ['data/raw/HI-Large_Patterns.txt',
                'src/labels/build_proxy.py', 'src/data/parse_patterns.py']}
    if cached['signature'] != expected:
        raise ValueError('Qualification cache does not match current source')
    shutil.copyfile(SOURCE_WORK / 'qualification_cache.joblib', WORK / 'qualification_cache.joblib')
    shutil.copyfile(SOURCE / 'train_fx_rates.csv', OUT / 'train_fx_rates.csv')
    print('Test observation prepared; original train FX and labels retained', flush=True)


def feature_worker(part):
    """Reuse original partition algorithm with separate paths and only test dates."""
    import src.models.hi_large_calendar_data as data
    data.CONFIG = OUT / 'extraction_config.yml'
    data.OUT, data.WORK, data.PREP = OUT, WORK, WORK / 'prepared'
    return data.feature_partition(part)


def features(config, workers=1):
    complete = OUT / 'features_complete.json'
    if complete.exists():
        saved = json.loads(complete.read_text())
        if saved['feature_sha256'] != digest(WORK / 'test_features.pkl'):
            raise ValueError('Saved test features changed')
        print('Completed test feature checkpoint retained', flush=True)
        return
    with ProcessPoolExecutor(max_workers=workers) as executor:
        jobs = [executor.submit(feature_worker, p) for p in range(config['partitions'])]
        for n, job in enumerate(as_completed(jobs), 1):
            part = job.result()
            print(f'Test features: {n}/{config["partitions"]} partitions (part {part})', flush=True)
    pieces, losses = [], []
    for part in range(config['partitions']):
        saved = joblib.load(WORK / f'features_part_{part:02d}.joblib')
        pieces.append(saved['tables']['test'])
        losses.append(saved['losses'])
    table = pd.concat(pieces, ignore_index=True).sort_values('account_id').reset_index(drop=True)
    removed = pd.concat(losses, ignore_index=True)
    if table.empty or table.account_id.isna().any() or not table.account_id.is_unique or set(table.label) != {0, 1}:
        raise ValueError('Invalid test population')
    columns = FEATURE_SETS[config['feature_set']]
    if np.isinf(table[columns].to_numpy(dtype=float)).any():
        raise ValueError('Infinite test feature')
    removed.to_csv(OUT / 'excluded_snapshot_eligible_accounts.csv', index=False)
    pairs = pd.read_csv(WORK / 'prepared/bank_account_pairs.csv.gz', dtype=str)
    counts = pairs.groupby('account').bank.nunique()
    pairs.loc[pairs.account.isin(counts.index[counts.gt(1)])].to_csv(OUT / 'excluded_ambiguous_accounts.csv', index=False)
    summary = dict(rows=len(table), positives=int(table.label.sum()),
        negatives=int(table.label.eq(0).sum()), feature_count=len(columns),
        sparse_positives=int((table.label.eq(1) & (table.inbound_txn_count + table.outbound_txn_count).le(
            config['sparse_max_external_transactions'])).sum()),
        excluded_eligible_rows=len(removed), excluded_eligible_positives=int(removed.label.sum()))
    pd.DataFrame([summary]).to_csv(OUT / 'population_summary.csv', index=False)
    if summary['excluded_eligible_positives']:
        coverage_decision(summary)
    table.to_pickle(WORK / 'test_features.pkl')
    write_json(complete, dict(**summary, feature_sha256=digest(WORK / 'test_features.pkl'),
        protocol_sha256=digest(OUT / 'frozen_protocol.json'), built_at_utc=utc_now()))
    print(f'Test features complete: {len(table):,} accounts / {int(table.label.sum())} positives', flush=True)


def score(config):
    complete = json.loads((OUT / 'features_complete.json').read_text())
    if complete['excluded_eligible_positives']:
        coverage_decision(complete)
    if complete['feature_sha256'] != digest(WORK / 'test_features.pkl'):
        raise ValueError('Test feature audit failed')
    table = pd.read_pickle(WORK / 'test_features.pkl')
    columns = FEATURE_SETS[config['feature_set']]
    ids, y = table.account_id.to_numpy(dtype=str), table.label.to_numpy(dtype=np.int8)
    counts = (table.inbound_txn_count + table.outbound_txn_count).to_numpy()
    sparse = counts <= config['sparse_max_external_transactions']
    scores = dict(account_ids=ids, y=y, counts=counts, rule_B=table.unique_all_counterparties.to_numpy())
    metrics = [dict(model='rule_B', seed=-1, **sparse_ranking_metrics(y, scores['rule_B'], sparse))]
    raw = table[columns].to_numpy(dtype=np.float64)
    del table
    checkpoint = OUT / 'seed_scores'
    checkpoint.mkdir(exist_ok=True)
    for arm in ['single', 'four']:
        target = WORK / f'{arm}_test_inputs.npy'
        transformed = np.lib.format.open_memmap(target, mode='w+', dtype=np.float64, shape=raw.shape)
        statistics = joblib.load(SOURCE_WORK / f'inputs_{arm}/preprocessing.joblib')
        transform_blocks(raw, transformed, statistics)
        for seed in config['seeds']:
            key = f'{arm}_{seed}'
            saved_path, metadata_path = checkpoint / f'{key}.npz', checkpoint / f'{key}.json'
            signature = dict(protocol_sha256=digest(OUT / 'frozen_protocol.json'), feature_sha256=complete['feature_sha256'],
                coverage_decision_sha256=digest(OUT / 'coverage_decision.json'))
            if metadata_path.exists():
                saved_meta = json.loads(metadata_path.read_text())
                if saved_meta['signature'] != signature or saved_meta['sha256'] != digest(saved_path):
                    raise ValueError('Test prediction checkpoint changed')
                with np.load(saved_path, allow_pickle=False) as saved:
                    np.testing.assert_array_equal(saved['account_ids'], ids)
                    np.testing.assert_array_equal(saved['y'], y)
                    prediction = saved['score'].copy()
            else:
                model = joblib.load(SOURCE_WORK / 'models' / f'{key}.joblib')
                started = perf_counter()
                prediction = predict_blocks(model, transformed)
                temporary = saved_path.with_suffix('.tmp.npz')
                np.savez_compressed(temporary, account_ids=ids, y=y, score=prediction)
                temporary.replace(saved_path)
                write_json(metadata_path, dict(signature=signature, sha256=digest(saved_path),
                    seconds=perf_counter()-started, scored_at_utc=utc_now(), model_refitted=False))
                del model
                gc.collect()
            scores[key] = prediction
            result = sparse_ranking_metrics(y, prediction, sparse)
            metrics.append(dict(model=arm, seed=seed, **result))
            print(f'Test {key}: AP={result["pr_auc_ap"]:.8f}, hits@100={result["hits_at_100"]}', flush=True)
        scores[f'{arm}_mean'] = np.mean([scores[f'{arm}_{seed}'] for seed in config['seeds']], axis=0)
        metrics.append(dict(model=f'{arm}_mean', seed=-1, **sparse_ranking_metrics(y, scores[f'{arm}_mean'], sparse)))
        del transformed
    np.savez_compressed(OUT / 'test_scores.npz', **scores)
    print('Computing 200-ranking random baseline', flush=True)
    metrics.append(dict(model='random', seed=0, **random_baseline(y, config['random_repeats'], 0)))
    pd.DataFrame(metrics).to_csv(OUT / 'test_metrics.csv', index=False)
    write_json(OUT / 'test_scored.json', dict(scored_at_utc=utc_now(), test_evaluated=True,
        coverage_decision_sha256=digest(OUT / 'coverage_decision.json'), zero_positive_loss_gate_met=False,
        model_refitted=False, features_sha256=complete['feature_sha256'], scores_sha256=digest(OUT / 'test_scores.npz'),
        protocol_sha256=digest(OUT / 'frozen_protocol.json'), runtime=verify_runtime(SOURCE)))


def diagnostics(config):
    metadata = json.loads((OUT / 'test_scored.json').read_text())
    if metadata['scores_sha256'] != digest(OUT / 'test_scores.npz'):
        raise ValueError('Test scores changed')
    if (OUT / 'diagnostics_complete.json').exists():
        print('Completed bootstrap retained', flush=True)
        return
    with np.load(OUT / 'test_scores.npz', allow_pickle=False) as saved:
        y = saved['y']
        score_sets = {k: saved[k] for k in ['single_mean', 'four_mean', 'rule_B']}
    print('Computing 500 paired class-stratified test bootstrap draws', flush=True)
    draws, intervals, differences = paired_bootstrap(y, score_sets, reference='single_mean')
    draws.to_csv(OUT / 'bootstrap_draws.csv', index=False)
    intervals.to_csv(OUT / 'bootstrap_intervals.csv', index=False)
    differences.to_csv(OUT / 'bootstrap_comparison.csv', index=False)
    rows = []
    for metric in intervals.metric.unique():
        paired = draws.pivot(index='repeat', columns='variant', values=metric)
        delta = paired.four_mean - paired.rule_B
        point = intervals.loc[intervals.metric.eq(metric)].set_index('variant').estimate
        rows.append(dict(variant='four_mean', reference='rule_B', metric=metric,
            estimate=point.four_mean-point.rule_B, lower_95=delta.quantile(.025), upper_95=delta.quantile(.975)))
    pd.DataFrame(rows).to_csv(OUT / 'bootstrap_vs_ruleB.csv', index=False)
    write_json(OUT / 'diagnostics_complete.json', dict(scores_sha256=metadata['scores_sha256'],
        repeats=500, seed=42, completed_at_utc=utc_now()))


def report(config):
    metrics = pd.read_csv(OUT / 'test_metrics.csv')
    population = pd.read_csv(OUT / 'population_summary.csv')
    differences = pd.read_csv(OUT / 'bootstrap_comparison.csv')
    ap = differences.loc[differences.variant.eq('four_mean') & differences.metric.eq('pr_auc_ap')].iloc[0]
    seeds = metrics.loc[metrics.model.isin(['single', 'four'])].pivot(index='seed', columns='model', values='pr_auc_ap')
    every_seed = bool((seeds.four > seeds.single).all())
    selected = metrics.loc[metrics.model.isin(['single_mean', 'four_mean', 'rule_B', 'random'])]
    columns = ['model', 'pr_auc_ap', 'hits_at_25', 'hits_at_50', 'hits_at_100',
        'precision_at_100', 'recall_at_100', 'lift_at_100', 'sparse_true_positives_at_100', 'sparse_false_positives_at_100']
    text = '# HI-Large Calendar November test\n\n'
    text += 'Authorized holdout evaluation on November 14, 2026. Observation October 30-November 2, '
    text += '2022; embargo November 3; labels November 4. Uses the six saved Calendar models '
    text += 'and their train-only preprocessing, with no refitting or tuning on test. All six '
    text += 'validation score vectors were reproduced before test extraction (absolute tolerance 1e-12).\n\n'
    text += 'On November 15, 2026, after the pre-score coverage audit and before any November '
    text += 'predictions, Poom explicitly authorized proceeding on the retained cohort with disclosure. '
    text += '**The zero-positive-loss data gate is not met:** 2,127 otherwise eligible account-number '
    text += 'rows were excluded, including one of 198 proxy-positive rows (197 retained). '
    text += 'The excluded number 81792A440 belongs to two banks. The original exclusion policy, '
    text += 'models, preprocessing and AP comparison criterion were retained. This is a documented '
    text += 'coverage exception, not evidence that the data gate passed.\n\n'
    text += '## Test population\n\n' + markdown(population) + '\n\n'
    text += '## Frozen-arm results\n\n' + markdown(selected[columns]) + '\n\n'
    text += 'Mean arms evaluate averaged account scores across seeds, not averaged per-seed AP. '
    text += 'Sparse means <=4 external observation transactions.\n\n'
    text += '## Primary comparison\n\n'
    text += f'Four minus single AP: {ap.estimate:.8f}, conditional 95% CI [{ap.lower_95:.8f}, {ap.upper_95:.8f}]. '
    text += f'All three seed pairs improve: {every_seed}. Frozen improvement criterion met: {bool(ap.lower_95 > 0 and every_seed)}.\n\n'
    text += markdown(differences.loc[differences.variant.eq('four_mean') & differences.metric.isin(
        ['pr_auc_ap', 'hits_at_25', 'hits_at_50', 'hits_at_100', 'recall_at_100'])]) + '\n\n'
    text += '## Per-seed results\n\n' + markdown(metrics[columns[:2] + ['seed', 'hits_at_100', 'recall_at_100']]) + '\n\n'
    text += '## Limits\n\nSynthetic proxy labels are not confirmed money mules. Results cover the retained '
    text += 'eligible cohort; ambiguous and unlabeled accounts are excluded. Negative eligibility uses '
    text += 'full-period pattern membership. Accounts can repeat across time; this is not an unseen-account '
    text += 'test. Four snapshots change negatives, positives, recency, repeated accounts and the SMOTE '
    text += 'multiplier together. Both trained arms use SMOTE; this does not compare against plain RF. '
    text += 'The 500 paired class-stratified account draws fix models/class counts and omit training, '
    text += 'selection and network/time dependence. No full Large Dataset Gate claim is made. '
    text += 'The November test is now used and must not be treated as untouched for later tuning.\n\n'
    text += 'Protocol: [frozen evaluation plan](../docs/hi_large_calendar_test_protocol.md). '
    text += 'Historical Calendar validation, September and Small outputs were retained.\n'
    REPORT.write_text(text, encoding='utf-8')
    EVIDENCE.mkdir(exist_ok=True)
    names = ['frozen_protocol.json', 'validation_reproduction.json', 'features_complete.json',
        'coverage_decision.json',
        'population_summary.csv', 'test_metrics.csv', 'test_scored.json', 'bootstrap_draws.csv',
        'bootstrap_intervals.csv', 'bootstrap_comparison.csv', 'bootstrap_vs_ruleB.csv', 'diagnostics_complete.json']
    for name in names:
        shutil.copyfile(OUT / name, EVIDENCE / name)
    write_json(EVIDENCE / 'manifest.json', {name: dict(bytes=(EVIDENCE/name).stat().st_size,
        sha256=digest(EVIDENCE/name)) for name in names})
    print(selected[columns].to_string(index=False), flush=True)
    print(f'COMPLETE: {REPORT}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=['all', 'preflight', 'prepare', 'features', 'score', 'diagnostics', 'report'], default='all')
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    config = freeze()
    stages = ['prepare', 'features', 'score', 'diagnostics', 'report'] if args.stage == 'all' else [args.stage]
    for stage in stages:
        started = perf_counter()
        if stage == 'features':
            features(config, args.workers)
        elif stage != 'preflight':
            globals()[stage](config)
        timing = OUT / 'stage_timings.csv'
        pd.DataFrame([dict(stage=stage, seconds=perf_counter()-started)]).to_csv(
            timing, mode='a', header=not timing.exists(), index=False)


if __name__ == '__main__':
    main()
