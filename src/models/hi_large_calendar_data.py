"""Bounded-memory data stages for the frozen HI-Large calendar experiment."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import json
from pathlib import Path
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
import yaml

from src.data.currency import usd_rates
from src.features.transaction import transaction_features
from src.features.temporal_behavior import temporal_behavior_features
from src.labels.snapshot import build_snapshot_labels
from src.models.preprocessing import FEATURE_SETS

CONFIG = Path('configs/hi_large_calendar.yml')
OUT = Path('data/processed/hi_large_calendar')
WORK = Path('data/interim/hi_large_calendar')
PREP = WORK / 'prepared'
REFERENCE = Path('data/processed/hi_large_experiment/20261019_031756_011235')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2), encoding='utf-8')


def load_design():
    from src.models.hi_large_calendar import validate_design
    config = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    validate_design(config)
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    from src.models.calendar_training import verify_runtime
    verify_runtime(OUT)
    frozen = OUT / 'frozen_config.yml'
    if frozen.exists() and yaml.safe_load(frozen.read_text()) != config:
        raise ValueError('Frozen C design changed; refusing to reuse outputs')
    if not frozen.exists():
        frozen.write_bytes(CONFIG.read_bytes())
    protected = OUT / 'protected_reference_hashes.json'
    paths = [CONFIG, REFERENCE / 'manifest.json',
             Path('reports/hi_large_human_audit_sample.csv'),
             Path('data/processed/hi_large_september/test_scores.npz'),
             Path('data/processed/hi_large_september/test_scored.json')]
    paths += [Path(f'data/processed/HI-Small_{name}_all_features.csv') for name in ['train', 'validation', 'test']]
    state = {str(path): digest(path) for path in paths if path.exists()}
    if protected.exists() and json.loads(protected.read_text()) != state:
        raise ValueError('A protected B/Small/reference artifact changed')
    if not protected.exists():
        write_json(protected, state)
    return config


def bucket(accounts, count):
    return (pd.util.hash_pandas_object(accounts, index=False) % count).to_numpy()


def read_partition(path):
    identifiers = {c: str for c in ['From Account', 'To Account']}
    identifiers.update({c: 'category' for c in ['From Bank', 'To Bank', 'Payment Format']})
    frame = pd.read_csv(path, dtype=identifiers)
    frame.Timestamp = pd.to_datetime(frame.Timestamp)
    return frame


def prepare(config):
    # Reuse the verified extractor, redirecting its cache/output only in this
    # process. It reads config['snapshots'], never config['reserved_test'].
    import src.models.hi_large_september as extractor
    old = extractor.OUT, extractor.PREP
    extractor.OUT, extractor.PREP = OUT, PREP
    try:
        manifest = json.loads((REFERENCE / 'manifest.json').read_text())
        extractor.prepare(config, REFERENCE, manifest)
    finally:
        extractor.OUT, extractor.PREP = old
    # Seed the unchanged full-pattern event cache from B only after matching its
    # own source signatures. This contains qualification evidence, not test
    # feature tables, per-day test label counts, or model scores.
    source = Path('data/interim/hi_large_september/qualification_cache.joblib')
    expected = {name: digest(name) for name in ['data/raw/HI-Large_Patterns.txt',
                'src/labels/build_proxy.py', 'src/data/parse_patterns.py']}
    if source.exists():
        cached = joblib.load(source)
        if cached['signature'] == expected:
            joblib.dump(cached, WORK / 'qualification_cache.joblib')
    if not (WORK / 'qualification_cache.joblib').exists():
        from src.data.parse_patterns import parse_patterns
        from src.labels.build_proxy import attempts_without_self_transfers, qualifying_events
        attempts = parse_patterns('data/raw/HI-Large_Patterns.txt')
        joblib.dump(dict(signature=expected,
            events=qualifying_events(attempts_without_self_transfers(attempts)),
            attempt_accounts={a for attempt in attempts for a in attempt.accounts}),
            WORK / 'qualification_cache.joblib')
    # FX statistics are fitted only to the first train observation. Keep the
    # small cross-currency subset, rather than a complete window in RAM.
    if not (OUT / 'train_fx_rates.csv').exists():
        frames = []
        snapshot = config['snapshots']['train']
        for part in range(config['partitions']):
            table = read_partition(PREP / f'part_{part:02d}.csv.gz')
            selected = table.loc[table.Timestamp.between(snapshot['observation_start'], snapshot['observation_end'])
                & table['Payment Currency'].ne(table['Receiving Currency'])]
            selected = selected.loc[bucket(selected['From Account'], config['partitions']) == part]
            frames.append(selected)
            del table
        rates = usd_rates(pd.concat(frames, ignore_index=True), until=snapshot['observation_end'])
        rates.to_csv(OUT / 'train_fx_rates.csv')
    write_json(OUT / 'data_prepared.json', dict(config_sha256=digest(CONFIG),
        preparation_sha256=digest(PREP / 'prepared.json'), test_evaluated=False,
        test_features_built=False, test_label_counts_inspected=False))


def rule_scores(window):
    external = window.loc[window['From Account'].ne(window['To Account'])]
    sides = pd.concat([
        external[['From Account', 'To Bank', 'To Account']].set_axis(['account', 'bank', 'cp'], axis=1),
        external[['To Account', 'From Bank', 'From Account']].set_axis(['account', 'bank', 'cp'], axis=1)])
    return sides.drop_duplicates().groupby('account', observed=True).size().rename('unique_all_counterparties')


def feature_partition(part):
    config = yaml.safe_load(CONFIG.read_text())
    cached = WORK / f'features_part_{part:02d}.joblib'
    if cached.exists():
        return part
    evidence = joblib.load(WORK / 'qualification_cache.joblib')
    pairs = pd.read_csv(PREP / 'bank_account_pairs.csv.gz', dtype=str)
    counts = pairs.groupby('account').bank.nunique()
    ambiguous = set(counts.index[counts.gt(1)])
    del pairs, counts
    rates = pd.read_csv(OUT / 'train_fx_rates.csv', index_col=0).iloc[:, 0]
    transactions = read_partition(PREP / f'part_{part:02d}.csv.gz')
    tables, losses = {}, []
    for name, snapshot in config['snapshots'].items():
        window = transactions.loc[transactions.Timestamp.between(
            snapshot['observation_start'], snapshot['observation_end'])].copy()
        labels = build_snapshot_labels(window, evidence['events'], evidence['attempt_accounts'], snapshot)
        labels = labels.loc[bucket(labels.account_id, config['partitions']) == part]
        trans = transaction_features(window, snapshot, rates).reindex(labels.account_id)
        lost = labels.loc[labels.account_id.isin(ambiguous)].merge(
            trans[['abs_total_flow', 'inbound_txn_count', 'outbound_txn_count']],
            left_on='account_id', right_index=True, validate='one_to_one')
        lost['snapshot'] = name
        losses.append(lost)
        labels = labels.loc[~labels.account_id.isin(ambiguous)]
        temporal = temporal_behavior_features(window, snapshot, rates, account_ids=set(labels.account_id))
        table = labels.merge(trans.reindex(labels.account_id).join(temporal).join(rule_scores(window)),
                             left_on='account_id', right_index=True, validate='one_to_one')
        assert len(table) == len(labels) and table.unique_all_counterparties.notna().all()
        tables[name] = table
        del window, trans, temporal
    temporary = cached.with_suffix('.tmp')
    joblib.dump(dict(tables=tables, losses=pd.concat(losses, ignore_index=True)), temporary)
    temporary.replace(cached)
    return part


def verify_feature_inputs(config):
    prepared = json.loads((OUT / 'data_prepared.json').read_text())
    assert prepared['config_sha256'] == digest(CONFIG)
    signature = {str(p): digest(p) for p in [CONFIG, Path(__file__),
        Path('src/features/transaction.py'), Path('src/features/temporal_behavior.py'),
        Path('src/labels/snapshot.py'), Path('src/labels/build_proxy.py'),
        Path('src/data/currency.py'), PREP / 'prepared.json', OUT / 'train_fx_rates.csv']}
    frozen = WORK / 'feature_signature.json'
    if frozen.exists() and json.loads(frozen.read_text()) != signature:
        raise ValueError('Feature inputs/code changed; inspect before reusing cached partitions')
    write_json(frozen, signature)
    return signature


def features(config, workers=2):
    signature = verify_feature_inputs(config)
    with ProcessPoolExecutor(max_workers=workers) as executor:
        jobs = [executor.submit(feature_partition, part) for part in range(config['partitions'])]
        for completed, job in enumerate(as_completed(jobs), 1):
            part = job.result()
            print(f'features: {completed}/{config["partitions"]} partitions complete (part {part})', flush=True)
    summary, losses = [], []
    for name in config['snapshots']:
        pieces = []
        for part in range(config['partitions']):
            saved = joblib.load(WORK / f'features_part_{part:02d}.joblib')
            pieces.append(saved['tables'][name])
            if name == 'train':
                losses.append(saved['losses'])
        table = pd.concat(pieces, ignore_index=True).sort_values('account_id').reset_index(drop=True)
        assert table.account_id.is_unique and set(table.label) == {0, 1}
        table.to_pickle(WORK / f'{name}_features.pkl')
        summary.append(dict(snapshot=name, rows=len(table), positives=int(table.label.sum()),
            sparse_positives=int((table.label.eq(1) & (table.inbound_txn_count + table.outbound_txn_count).le(
                config['sparse_max_external_transactions'])).sum())))
        del pieces, table
    lost = pd.concat(losses, ignore_index=True)
    for item in summary:
        removed = lost.loc[lost.snapshot.eq(item['snapshot'])]
        item.update(excluded_eligible_rows=len(removed), excluded_eligible_positives=int(removed.label.sum()))
    lost.to_csv(OUT / 'excluded_snapshot_eligible_accounts.csv', index=False)
    pd.DataFrame(summary).to_csv(OUT / 'population_summary.csv', index=False)
    pairs = pd.read_csv(PREP / 'bank_account_pairs.csv.gz', dtype=str)
    banks = pairs.groupby('account').bank.nunique()
    pairs.loc[pairs.account.isin(banks.index[banks.gt(1)])].to_csv(OUT / 'excluded_ambiguous_accounts.csv', index=False)
    write_json(OUT / 'features_complete.json', dict(config_sha256=digest(CONFIG),
        feature_signature=signature, hashes={name: digest(WORK / f'{name}_features.pkl') for name in config['snapshots']},
        feature_count=len(FEATURE_SETS[config['feature_set']]), test_evaluated=False,
        test_features_built=False, test_label_counts_inspected=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=['prepare', 'profile', 'features'], required=True)
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    config = load_design()
    started = perf_counter()
    if args.stage == 'prepare':
        prepare(config)
    elif args.stage == 'profile':
        verify_feature_inputs(config)
        feature_partition(0)
        try:
            import psutil
            usage = psutil.Process().memory_info()
            peak = getattr(usage, 'peak_wset', usage.rss)
            write_json(OUT / 'feature_resource_profile.json', dict(peak_rss_bytes=peak,
                available_bytes=psutil.virtual_memory().available,
                seconds=perf_counter()-started, partition=0))
            print(f'Feature partition peak working set: {peak / 1e9:.3f} GB', flush=True)
        except ImportError:
            print('Resource telemetry unavailable; retain conservative worker count', flush=True)
    else:
        features(config, args.workers)
    timing = OUT / 'stage_timings.csv'
    pd.DataFrame([dict(stage=args.stage, seconds=perf_counter()-started)]).to_csv(
        timing, mode='a', header=not timing.exists(), index=False)


if __name__ == '__main__':
    main()
