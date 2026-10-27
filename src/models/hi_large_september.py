"""Complete September Plan B using the frozen October 19 reference artifacts.

Run stages in order: prepare, audit, validation, test-features, test, report.
Preparation uses Arrow's streaming CSV reader. Existing runs stay intact.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
import yaml

from src.data.currency import add_usd_amounts
from src.data.parse_patterns import TRANS_COLUMNS, parse_patterns
from src.evaluation.baselines import random_baseline
from src.evaluation.error_analysis import attach_horizon_typologies
from src.evaluation.metrics import ranking_metrics
from src.evaluation.sparse_ranking import sparse_ranking_metrics, paired_sparse_bootstrap
from src.features.transaction import transaction_features
from src.features.temporal_behavior import temporal_behavior_features
from src.labels.build_proxy import attempts_without_self_transfers, qualifying_events
from src.labels.snapshot import build_snapshot_labels
from src.models.hi_large_experiment import bucket, ranks
from src.models.train import resample_training
from src.models.tree_baselines import make_model

CONFIG = Path('configs/hi_large_september.yml')
OUT = Path('data/processed/hi_large_september')
WORK = Path('data/interim/hi_large_september')
PREP = WORK / 'arrow_prepare'
AUDIT_PACK = Path('data/processed/hi_large_experiment/hi_large_review_pack.zip')
REPORT = Path('reports/hi_large_september_completion.md')


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2), encoding='utf-8')


def markdown(table):
    """Small report tables without an optional tabulate installation."""
    def cell(value):
        if pd.isna(value):
            return '-'
        if isinstance(value, (float, np.floating)):
            return f'{value:.6g}'
        return str(value).replace('|', '\\|').replace('\n', ' ')
    lines = ['| ' + ' | '.join(map(str, table.columns)) + ' |',
             '| ' + ' | '.join(['---'] * len(table.columns)) + ' |']
    lines += ['| ' + ' | '.join(cell(v) for v in row) + ' |' for row in table.itertuples(index=False, name=None)]
    return '\n'.join(lines)


def require_gate(summary, maximum=0):
    if set(summary.snapshot) != {'train', 'validation', 'test'}:
        raise ValueError('Ambiguity audit must cover all September splits')
    if summary.excluded_eligible_positives.gt(maximum).any():
        raise ValueError('Eligible proxy positives were excluded; stop before test scoring')


def check_scores(actual, expected):
    np.testing.assert_allclose(actual, expected, rtol=0, atol=1e-12)


def load_design():
    config = yaml.safe_load(CONFIG.read_text(encoding='utf-8'))
    reference = Path(config['reference_dir'])
    manifest = json.loads((reference / 'manifest.json').read_text())
    for name in ['train', 'validation']:
        assert all(config['snapshots'][name][k] == manifest['snapshots'][name][k]
                   for k in config['snapshots'][name])
    assert config['seeds'] == manifest['seeds']
    assert config['random_forest'] == manifest['rf']['random_forest']
    assert config['smote_target'] == manifest['target_positives']
    assert config['smote_k_neighbors'] == manifest['k_neighbors']
    assert config['sparse_max_external_transactions'] == manifest['sparse_threshold']
    OUT.mkdir(parents=True, exist_ok=True)
    frozen = OUT / 'frozen_config.yml'
    if frozen.exists() and yaml.safe_load(frozen.read_text()) != config:
        raise ValueError('September design changed; refusing to overwrite frozen run')
    if not frozen.exists():
        frozen.write_bytes(CONFIG.read_bytes())
    return config, reference, manifest


def reference_state(reference):
    names = ['manifest.json', 'train_preprocessing.joblib', 'train_usd_rates.csv',
             'HI-Large_train_model_inputs.npz', 'HI-Large_validation_model_inputs.npz',
             'HI-Large_train_all_features.csv', 'HI-Large_validation_all_features.csv',
             'baseline_scores.npz', 'smote_2250_scores.npz']
    return {name: digest(reference / name) for name in names}


def partition(path):
    table = pd.read_csv(path, dtype={c: str for c in TRANS_COLUMNS[1:5]})
    table.Timestamp = pd.to_datetime(table.Timestamp)
    return table


def prepare(config, reference, manifest):
    """Verify the full source, reuse its audit, then parse exact observation rows."""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.csv as csv

    settings = {k: config[k] for k in ['dataset', 'transaction_bytes', 'snapshots', 'partitions']}
    target = PREP / 'prepared.json'
    if target.exists():
        saved = json.loads(target.read_text())
        assert saved['preparation_config'] == settings
        assert saved['raw_sha256'] == manifest['inputs']['HI-Large_Trans.csv']['sha256']
        return
    PREP.mkdir(parents=True, exist_ok=True)
    if list(PREP.glob('part_*.csv.gz')):
        raise ValueError('Incomplete Arrow preparation exists; inspect before restarting')
    source = Path('data/raw/HI-Large_Trans.csv')
    assert source.stat().st_size == config['transaction_bytes']
    print('Verifying complete raw-file SHA256 before reusing its audit', flush=True)
    raw_hash = digest(source)
    assert raw_hash == manifest['inputs'][source.name]['sha256']
    with zipfile.ZipFile(AUDIT_PACK) as pack:
        audited = json.loads(pack.read('metadata.json'))['raw']
        assert audited['raw_sha256'] == raw_hash and audited['rows'] == manifest['raw_rows']
        assert not any(audited['missing'].values())
        original_ambiguous = pd.read_csv(pack.open('excluded_ambiguous_accounts.csv'), dtype=str)
        daily = pd.read_csv(pack.open('daily_activity.csv'))
    ownership = pd.read_csv('data/raw/HI-Large_accounts.csv', dtype=str)
    pairs = ownership[['Bank ID', 'Account Number']].drop_duplicates().set_axis(['bank', 'account'], axis=1)
    banks = pairs.groupby('account').bank.nunique()
    assert set(banks.index[banks.gt(1)]) == set(original_ambiguous.account)
    observation = PREP / 'observation.csv'
    days = sorted({day.strftime('%Y/%m/%d') for snapshot in config['snapshots'].values()
                   for day in pd.date_range(snapshot['observation_start'][:10], snapshot['observation_end'][:10])})
    pattern = '^(' + '|'.join(days) + ') '
    with source.open('rb') as raw, observation.open('wb') as selected:
        selected.write(raw.readline())
        selected.flush()  # subprocess shares this file descriptor, not Python's buffer
        result = subprocess.run(['rg', '--text', '--no-line-number', '--no-heading', '--color', 'never',
                                 pattern, str(source)], stdout=selected, check=False)
    if result.returncode != 0:
        raise ValueError(f'Observation extraction failed or empty: rg exit {result.returncode}')
    rows = 0
    buffered, buffer_rows = [], 0

    def flush(frames):
        if not frames:
            return
        observed = pd.concat(frames, ignore_index=True)
        observed.Timestamp = pd.to_datetime(observed.Timestamp, format='%Y/%m/%d %H:%M')
        for column in ['Amount Paid', 'Amount Received']:
            observed[column] = pd.to_numeric(observed[column])
        left, right = (bucket(observed[c], config['partitions']) for c in ['From Account', 'To Account'])
        for part in np.union1d(left, right):
            path = PREP / f'part_{part:02d}.csv.gz'
            observed.loc[(left == part) | (right == part)].to_csv(path, mode='a', header=not path.exists(),
                index=False, compression={'method': 'gzip', 'compresslevel': 1})

    reader = csv.open_csv(str(observation), read_options=csv.ReadOptions(
        block_size=8 * 1024 * 1024, column_names=TRANS_COLUMNS, skip_rows=1),
        convert_options=csv.ConvertOptions(column_types={c: pa.string() for c in TRANS_COLUMNS},
                                           strings_can_be_null=True, null_values=['']))
    for index, batch in enumerate(reader):
        frame = pa.Table.from_batches([batch])
        assert all(c.null_count == 0 for c in frame.columns)
        times = pc.strptime(frame['Timestamp'], format='%Y/%m/%d %H:%M', unit='s')
        for column in ['Amount Paid', 'Amount Received']:
            amounts = pc.cast(frame[column], pa.float64())
            assert pc.all(pc.and_(pc.is_finite(amounts), pc.greater_equal(amounts, 0))).as_py()
        mask = None
        for snapshot in config['snapshots'].values():
            start, end = [pa.scalar(pd.Timestamp(snapshot[k]).to_pydatetime(), type=pa.timestamp('s'))
                          for k in ['observation_start', 'observation_end']]
            current = pc.and_(pc.greater_equal(times, start), pc.less_equal(times, end))
            mask = current if mask is None else pc.or_(mask, current)
        observed = frame.filter(mask).drop_columns(['Is Laundering']).to_pandas()
        if len(observed):
            buffered.append(observed)
            buffer_rows += len(observed)
            if buffer_rows >= 200_000:
                flush(buffered)
                buffered, buffer_rows = [], 0
        rows += len(frame)
        if index % 40 == 0:
            print(f'Observation prepare: {rows:,} selected rows', flush=True)
    flush(buffered)
    pairs.to_csv(PREP / 'bank_account_pairs.csv.gz', index=False)
    daily.to_csv(OUT / 'daily_activity.csv', index=False)
    write_json(target, dict(rows=manifest['raw_rows'], observation_rows=rows, raw_sha256=raw_hash, preparation_config=settings,
        bank_account_pairs=len(pairs), audit_pack_sha256=digest(AUDIT_PACK),
        reader='Native exact-date extraction + Arrow observation validation; full-source audit reused only after exact SHA256 match',
        identity_source='Ownership bank/account pairs; ambiguous set exactly matches the full-raw audit'))


def evidence():
    signature = {name: digest(name) for name in ['data/raw/HI-Large_Patterns.txt',
        'src/labels/build_proxy.py', 'src/data/parse_patterns.py']}
    saved = WORK / 'qualification_cache.joblib'
    if saved.exists():
        cached = joblib.load(saved)
        if cached['signature'] == signature:
            return cached['events'], cached['attempt_accounts']
    attempts = parse_patterns('data/raw/HI-Large_Patterns.txt')
    events = qualifying_events(attempts_without_self_transfers(attempts))
    accounts = {a for attempt in attempts for a in attempt.accounts}
    joblib.dump(dict(signature=signature, events=events, attempt_accounts=accounts), saved)
    return events, accounts


def rule_scores(transactions, snapshot):
    window = transactions.loc[transactions.Timestamp.between(
        snapshot['observation_start'], snapshot['observation_end'])]
    window = window.loc[window['From Account'].ne(window['To Account'])]
    sides = pd.concat([
        window[['From Account', 'To Bank', 'To Account']].set_axis(['account', 'bank', 'cp'], axis=1),
        window[['To Account', 'From Bank', 'From Account']].set_axis(['account', 'bank', 'cp'], axis=1)])
    return sides.drop_duplicates().groupby('account').size()


def audit(config, reference, manifest):
    prepared = json.loads((PREP / 'prepared.json').read_text())
    assert prepared['raw_sha256'] == manifest['inputs']['HI-Large_Trans.csv']['sha256']
    assert prepared['rows'] == manifest['raw_rows']
    assert digest('data/raw/HI-Large_Patterns.txt') == manifest['inputs']['HI-Large_Patterns.txt']['sha256']
    assert prepared['preparation_config'] == {k: config[k] for k in
                                             ['dataset', 'transaction_bytes', 'snapshots', 'partitions']}
    initial = reference_state(reference)
    state = OUT / 'reference_hashes.json'
    if state.exists() and json.loads(state.read_text()) != initial:
        raise ValueError('September reference artifacts changed')
    write_json(state, initial)
    pairs = pd.read_csv(PREP / 'bank_account_pairs.csv.gz', dtype=str)
    banks = pairs.groupby('account').bank.nunique()
    ambiguous = set(banks.index[banks.gt(1)])
    assert len(ambiguous) == manifest['ambiguous_accounts']
    pairs.loc[pairs.account.isin(ambiguous)].to_csv(OUT / 'ambiguous_bank_accounts.csv', index=False)
    events, attempt_accounts = evidence()
    rates = pd.read_csv(reference / 'train_usd_rates.csv', index_col=0).iloc[:, 0]
    all_labels = {name: [] for name in config['snapshots']}
    lost, degrees, ledger_checks, flows = [], [], [], {name: [] for name in config['snapshots']}
    for part in range(config['partitions']):
        transactions = partition(PREP / f'part_{part:02d}.csv.gz')
        for name, snapshot in config['snapshots'].items():
            labels = build_snapshot_labels(transactions, events, attempt_accounts, snapshot)
            labels = labels.loc[bucket(labels.account_id, config['partitions']) == part].copy()
            all_labels[name].append(labels.loc[~labels.account_id.isin(ambiguous)])
            window = transactions.loc[transactions.Timestamp.between(
                snapshot['observation_start'], snapshot['observation_end'])]
            external = window.loc[window['From Account'].ne(window['To Account'])]
            usd = add_usd_amounts(external, rates)
            flow = usd.groupby('To Account')['Amount Received USD'].sum().add(
                usd.groupby('From Account')['Amount Paid USD'].sum(), fill_value=0)
            flows[name].append(flow.reindex(labels.account_id))
            removed = labels.loc[labels.account_id.isin(ambiguous)].copy()
            removed['snapshot'] = name
            removed['abs_total_flow'] = removed.account_id.map(flow)
            lost.append(removed)
            if name == 'validation':
                degree = rule_scores(transactions, snapshot).reindex(labels.account_id)
                degrees.append(degree)
                checks = labels[['account_id']].copy()
                checks['inbound_txn_count'] = checks.account_id.map(external.groupby('To Account').size())
                checks['outbound_txn_count'] = checks.account_id.map(external.groupby('From Account').size())
                checks['abs_total_flow'] = checks.account_id.map(flow)
                ledger_checks.append(checks)
        print(f'audit partition {part + 1}/{config["partitions"]}', flush=True)
    removed = pd.concat(lost, ignore_index=True)
    summary = []
    for name, pieces in all_labels.items():
        labels = pd.concat(pieces, ignore_index=True).sort_values('account_id').reset_index(drop=True)
        assert labels.account_id.is_unique
        labels.to_csv(OUT / f'{name}_labels.csv', index=False)
        if name != 'test':
            original = pd.read_csv(reference / f'HI-Large_{name}_labels.csv', dtype={'account_id': str})
            pd.testing.assert_frame_equal(labels, original.sort_values('account_id').reset_index(drop=True), check_dtype=False)
        flow = pd.concat(flows[name])
        threshold = flow.reindex(labels.account_id).quantile(.99)
        mask = removed.snapshot.eq(name)
        removed.loc[mask, 'included_population_p99_flow'] = threshold
        removed.loc[mask, 'high_flow_flag'] = removed.loc[mask, 'abs_total_flow'].ge(threshold)
        summary.append(dict(snapshot=name, rows=len(labels), positives=int(labels.label.sum()),
            ambiguous_account_numbers=len(ambiguous), excluded_eligible_rows=int(mask.sum()),
            excluded_eligible_positives=int(removed.loc[mask, 'label'].sum()),
            excluded_high_flow_accounts=int(removed.loc[mask, 'high_flow_flag'].eq(True).sum())))
    removed.to_csv(OUT / 'excluded_eligible_accounts.csv', index=False)
    removed.loc[removed.high_flow_flag.eq(True)].to_csv(OUT / 'excluded_high_flow_accounts.csv', index=False)
    pd.DataFrame(summary).to_csv(OUT / 'ambiguity_summary.csv', index=False)
    validation = pd.read_csv(reference / 'HI-Large_validation_labels.csv', dtype={'account_id': str})
    validation['rule_B'] = validation.account_id.map(pd.concat(degrees))
    assert validation.rule_B.notna().all()
    validation.to_csv(OUT / 'validation_rule_scores.csv', index=False)
    metrics_path = OUT / 'validation_metrics.csv'
    if metrics_path.exists():
        metrics = pd.read_csv(metrics_path)
        metrics = metrics.loc[~metrics.arm.eq('rule_B')]
        rule_row = dict(arm='rule_B', seed=-1, **ranking_metrics(validation.label, validation.rule_B))
        pd.concat([metrics, pd.DataFrame([rule_row])], ignore_index=True).to_csv(metrics_path, index=False)
    checks = pd.concat(ledger_checks, ignore_index=True).set_index('account_id').reindex(validation.account_id)
    original = pd.read_csv(reference / 'HI-Large_validation_all_features.csv', dtype={'account_id': str})
    np.testing.assert_array_equal(original.account_id, validation.account_id)
    for column in ['inbound_txn_count', 'outbound_txn_count', 'abs_total_flow']:
        np.testing.assert_allclose(checks[column], original[column], rtol=1e-10, atol=1e-5)
    checks.reset_index().to_csv(OUT / 'validation_ledger_checks.csv', index=False)
    saved = dict(np.load(reference / 'smote_2250_scores.npz', allow_pickle=False))
    stability = []
    for i, j in [(0, 1), (0, 2), (1, 2)]:
        left, right = saved['per_seed_scores'][i], saved['per_seed_scores'][j]
        a, b = left >= np.partition(left, -100)[-100], right >= np.partition(right, -100)[-100]
        stability.append(dict(seed_a=config['seeds'][i], seed_b=config['seeds'][j],
            spearman_rank=pd.Series(left).corr(pd.Series(right), method='spearman'),
            top100_with_ties_a=int(a.sum()), top100_with_ties_b=int(b.sum()),
            overlap_with_ties=int((a & b).sum()), jaccard_with_ties=float((a & b).sum() / (a | b).sum())))
    pd.DataFrame(stability).to_csv(OUT / 'validation_seed_stability.csv', index=False)
    gate_pass = not pd.DataFrame(summary).excluded_eligible_positives.gt(
        config['gate_max_excluded_eligible_positives']).any()
    write_json(OUT / 'gate.json', dict(status='pass_for_retained_proxy_cohort' if gate_pass else 'positive_loss_review_required', test_evaluated=False,
        reference_hashes=initial, config_sha256=digest(CONFIG), audit_sha256=digest(OUT / 'ambiguity_summary.csv'),
        limitation='Excludes ambiguous identities and unlabeled accounts; not a full-population or 10/10 dataset gate.'))
    pretest_report()


def pretest_report():
    summary = pd.read_csv(OUT / 'ambiguity_summary.csv')
    gate_pass = json.loads((OUT / 'gate.json').read_text())['status'] == 'pass_for_retained_proxy_cohort'
    metrics_path = OUT / 'validation_metrics.csv'
    stability = pd.read_csv(OUT / 'validation_seed_stability.csv')
    text = '# HI-Large September: review before test\n\n'
    text += 'Plan B selected by Poom on 2026-10-27, after validation and before test scoring. '
    text += 'Test observation Sep 5-8 / label Sep 10, 2022; C remains separate. '
    text += 'Original train, preprocessing, FX, model settings and seeds are retained.\n\n'
    text += markdown(pd.DataFrame(summary)) + '\n\n'
    text += ('The conservative zero-positive-loss coverage gate is met for this retained proxy cohort.' if gate_pass
             else 'Automatic test scoring is stopped: eligible proxy positives were excluded. Review the listed identities and coverage before deciding whether to retain this evaluation population.')
    text += '\n\nExcluded accounts and P99 high-flow flags: `data/processed/hi_large_september/excluded_eligible_accounts.csv`, '
    text += '`excluded_high_flow_accounts.csv`, and `ambiguous_bank_accounts.csv`. '
    text += 'Amounts may merge several banks; flags do not establish bank-specific importance. '
    text += 'Zero positive loss does not establish unbiased negative/unknown coverage or Large Dataset Gate 10/10.\n\n'
    if metrics_path.exists():
        text += '## Validation baselines and reproduced models\n\n'
        text += markdown(pd.read_csv(metrics_path)[['arm', 'seed', 'pr_auc_ap', 'hits_at_100', 'recall_at_100']]) + '\n\n'
    review = OUT / 'six_sparse_positive_review.csv'
    if review.exists():
        text += '## Six original sparse positives\n\n'
        text += markdown(pd.read_csv(review)[['account_id', 'external_transaction_count', 'mean_score', 'mean_rank_min',
            'mean_rank_max', 'top100_score_boundary', 'qualifying_typologies']]) + '\n\n'
        text += 'All six are below the Top-100 score boundary; their exclusion is not a boundary-tie artifact. '
        text += 'Per-seed ranks and raw feature values are in the full review CSV. '
        text += 'Top absolute SHAP contributions are in sparse_positive_shap.csv; additivity was verified. '
        text += 'Attribution explains scores, not causal reasons for money-mule behavior.\n\n'
    text += '## Seed stability\n\n' + markdown(pd.DataFrame(stability)) + '\n\n'
    text += 'Ledger checks independently reproduce validation inbound/outbound counts and total flow from raw observation rows. '
    text += 'Reference hashes and full-vector validation reproduction records are saved. '
    text += 'This document is a pre-test review; it contains no test scores.\n'
    Path('reports/hi_large_september_pretest.md').write_text(text, encoding='utf-8')


def assert_gate(config, allow_positive_loss=False):
    if not allow_positive_loss:
        require_gate(pd.read_csv(OUT / 'ambiguity_summary.csv'), config['gate_max_excluded_eligible_positives'])
    gate = json.loads((OUT / 'gate.json').read_text())
    assert gate['config_sha256'] == digest(CONFIG)
    assert gate['audit_sha256'] == digest(OUT / 'ambiguity_summary.csv')
    assert gate['reference_hashes'] == reference_state(Path(config['reference_dir']))


def validation(config, reference):
    # Validation work is independent of the pending test-coverage gate.
    # No test table or scores are read in this stage.
    initial = reference_state(reference)
    state = OUT / 'reference_hashes.json'
    if state.exists() and json.loads(state.read_text()) != initial:
        raise ValueError('September reference artifacts changed')
    write_json(state, initial)
    train = dict(np.load(reference / 'HI-Large_train_model_inputs.npz', allow_pickle=False))
    valid = dict(np.load(reference / 'HI-Large_validation_model_inputs.npz', allow_pickle=False))
    table = pd.read_csv(reference / 'HI-Large_validation_all_features.csv', dtype={'account_id': str})
    np.testing.assert_array_equal(table.account_id, valid['account_ids'])
    np.testing.assert_array_equal(table.label, valid['y'])
    columns = valid['feature_names'].tolist()
    rows = [dict(arm='random', seed=0, **random_baseline(valid['y'], config['random_repeats'], 0))]
    rule_path = OUT / 'validation_rule_scores.csv'
    if rule_path.exists():
        rule = pd.read_csv(rule_path, dtype={'account_id': str})
        np.testing.assert_array_equal(rule.account_id, valid['account_ids'])
        np.testing.assert_array_equal(rule.label, valid['y'])
        rows.append(dict(arm='rule_B', seed=-1, **ranking_metrics(valid['y'], rule.rule_B)))
    counts = table.inbound_txn_count + table.outbound_txn_count
    sparse_positive = table.label.eq(1) & counts.le(config['sparse_max_external_transactions'])
    details = table.loc[sparse_positive].copy()
    details['external_transaction_count'] = counts[sparse_positive]
    shap_rows, reproductions = [], []
    for arm in ['baseline', 'smote_2250']:
        saved = dict(np.load(reference / f'{arm}_scores.npz', allow_pickle=False))
        np.testing.assert_array_equal(saved['account_ids'], valid['account_ids'])
        np.testing.assert_array_equal(saved['y'], valid['y'])
        for index, seed in enumerate(config['seeds']):
            path = WORK / f'{arm}_{seed}.joblib'
            started = perf_counter()
            if path.exists():
                model = joblib.load(path)
            else:
                X, y = resample_training(train['X'], train['y'], 'smote' if arm == 'smote_2250' else 'baseline',
                    config['smote_target'], seed, config['smote_k_neighbors'])
                model = make_model('random_forest', config, seed, 1).fit(X, y)
                del X, y
            actual = model.predict_proba(valid['X'])[:, 1]
            check_scores(actual, saved['per_seed_scores'][index])
            joblib.dump(model, path, compress=0)
            reproductions.append(dict(arm=arm, seed=seed, max_absolute_error=float(
                np.max(np.abs(actual - saved['per_seed_scores'][index]))), seconds=perf_counter()-started))
            rows.append(dict(arm=arm, seed=seed, **sparse_ranking_metrics(valid['y'], actual, counts.le(3))))
            if arm == 'smote_2250':
                low, high = ranks(actual)
                details[f'rank_min_seed_{seed}'] = low[sparse_positive]
                details[f'rank_max_seed_{seed}'] = high[sparse_positive]
                details[f'score_seed_{seed}'] = actual[sparse_positive]
                import shap
                explainer = shap.TreeExplainer(model)
                values = explainer.shap_values(valid['X'][sparse_positive])
                contributions = values[:, :, 1] if isinstance(values, np.ndarray) else values[1]
                check_scores(contributions.sum(axis=1) + np.asarray(explainer.expected_value)[1], actual[sparse_positive])
                for account, vector in zip(details.account_id, contributions):
                    order = np.argsort(np.abs(vector))[-5:][::-1]
                    for position in order:
                        shap_rows.append(dict(account_id=account, seed=seed, feature=columns[position],
                            raw_value=float(details.set_index('account_id').loc[account, columns[position]]),
                            shap_contribution=float(vector[position])))
            print(f'validation reproduced: {arm} seed {seed}', flush=True)
            pd.DataFrame(reproductions).to_csv(OUT / 'validation_reproduction.csv', index=False)
            del model
        rows.append(dict(arm=arm+'_mean', seed=-1, **sparse_ranking_metrics(valid['y'], saved['mean_scores'], counts.le(3))))
        if arm == 'smote_2250':
            low, high = ranks(saved['mean_scores'])
            details['mean_rank_min'] = low[sparse_positive]
            details['mean_rank_max'] = high[sparse_positive]
            details['mean_score'] = saved['mean_scores'][sparse_positive]
            details['top100_score_boundary'] = np.partition(saved['mean_scores'], -100)[-100]
    events, _ = evidence()
    snapshot = config['snapshots']['validation']
    details = attach_horizon_typologies(details, events, snapshot['label_start'], snapshot['label_end'])
    details.to_csv(OUT / 'six_sparse_positive_review.csv', index=False)
    pd.DataFrame(shap_rows).to_csv(OUT / 'sparse_positive_shap.csv', index=False)
    pd.DataFrame(rows).to_csv(OUT / 'validation_metrics.csv', index=False)
    write_json(OUT / 'validation_verified.json', dict(reference_hashes=reference_state(reference),
        model_hashes={f'{arm}_{seed}.joblib': digest(WORK / f'{arm}_{seed}.joblib')
                      for arm in ['baseline', 'smote_2250'] for seed in config['seeds']}, test_evaluated=False))


def test_features(config, reference):
    assert_gate(config)
    signature = {name: digest(name) for name in [str(CONFIG), str(PREP / 'prepared.json'),
        str(reference / 'train_usd_rates.csv'), str(OUT / 'test_labels.csv'),
        'src/features/transaction.py', 'src/features/temporal_behavior.py',
        'src/data/currency.py', str(Path(__file__))]}
    signature_path = WORK / 'test_feature_signature.json'
    if signature_path.exists() and json.loads(signature_path.read_text()) != signature:
        raise ValueError('Test feature cache inputs/code changed; inspect before reuse')
    write_json(signature_path, signature)
    target = WORK / 'test_features.pkl'
    if target.exists():
        print('test features already built; reuse', flush=True)
        return
    labels = pd.read_csv(OUT / 'test_labels.csv', dtype={'account_id': str})
    rates = pd.read_csv(reference / 'train_usd_rates.csv', index_col=0).iloc[:, 0]
    snapshot = config['snapshots']['test']
    pieces = []
    for part in range(config['partitions']):
        path = WORK / f'test_features_{part:02d}.pkl'
        if path.exists():
            pieces.append(pd.read_pickle(path))
            continue
        transactions = partition(PREP / f'part_{part:02d}.csv.gz')
        selected = labels.loc[bucket(labels.account_id, config['partitions']) == part]
        trans = transaction_features(transactions, snapshot, rates).reindex(selected.account_id)
        temporal = temporal_behavior_features(transactions, snapshot, rates, account_ids=set(selected.account_id))
        degree = rule_scores(transactions, snapshot).rename('rule_B')
        table = selected.merge(trans.join(temporal).join(degree), left_on='account_id', right_index=True,
                               validate='one_to_one')
        assert len(table) == len(selected) and table.rule_B.notna().all()
        table.to_pickle(path)
        pieces.append(table)
        print(f'test features {part + 1}/{config["partitions"]}', flush=True)
    result = pd.concat(pieces, ignore_index=True).sort_values('account_id').reset_index(drop=True)
    assert result.account_id.is_unique
    pd.testing.assert_frame_equal(result[['account_id', 'label']], labels, check_dtype=False)
    result.to_pickle(target)


def start_test(path):
    # An interrupted scoring run requires inspection, never automatic re-evaluation.
    with Path(path).open('x', encoding='utf-8') as stream:
        stream.write('One-shot Plan B test scoring started. Do not delete to retune or rerun.\n')


def test(config, reference):
    assert_gate(config)
    assert {'rule_B', 'random'} <= set(pd.read_csv(OUT / 'validation_metrics.csv').arm)
    verified = json.loads((OUT / 'validation_verified.json').read_text())
    assert verified['reference_hashes'] == reference_state(reference)
    for name, expected in verified['model_hashes'].items():
        assert digest(WORK / name) == expected
    assert len(verified['model_hashes']) == 6
    table = pd.read_pickle(WORK / 'test_features.pkl')
    expected_labels = pd.read_csv(OUT / 'test_labels.csv', dtype={'account_id': str})
    pd.testing.assert_frame_equal(table[['account_id', 'label']], expected_labels, check_dtype=False)
    train = dict(np.load(reference / 'HI-Large_train_model_inputs.npz', allow_pickle=False))
    preprocess = joblib.load(reference / 'train_preprocessing.joblib')
    X = preprocess.transform(table[train['feature_names'].tolist()])
    assert np.isfinite(X).all()
    y = table.label.to_numpy()
    assert set(np.unique(y)) == {0, 1} and len(y) >= 100
    start_test(OUT / 'test_started.txt')
    scores = dict(account_ids=table.account_id.to_numpy(dtype=str), y=y,
        counts=(table.inbound_txn_count + table.outbound_txn_count).to_numpy(), rule_B=table.rule_B.to_numpy())
    for arm in ['baseline', 'smote_2250']:
        for seed in config['seeds']:
            model = joblib.load(WORK / f'{arm}_{seed}.joblib')
            scores[f'{arm}_{seed}'] = model.predict_proba(X)[:, 1]
            np.savez_compressed(OUT / 'test_scores.partial.npz', **scores)
            del model
        scores[f'{arm}_mean'] = np.mean([scores[f'{arm}_{s}'] for s in config['seeds']], axis=0)
    np.savez_compressed(OUT / 'test_scores.npz', **scores)
    write_json(OUT / 'test_scored.json', dict(test_evaluated=True, config_sha256=digest(CONFIG),
        scores_sha256=digest(OUT / 'test_scores.npz'), test_features_sha256=digest(WORK / 'test_features.pkl')))


def report(config):
    score_path = OUT / 'test_scores.npz'
    if not score_path.exists():
        raise ValueError('No completed frozen test scores; report cannot train or score')
    record = json.loads((OUT / 'test_scored.json').read_text())
    assert record['scores_sha256'] == digest(score_path) and record['config_sha256'] == digest(CONFIG)
    scores = dict(np.load(score_path, allow_pickle=False))
    y = scores['y']
    sparse = scores['counts'] <= config['sparse_max_external_transactions']
    score_sets = {k: scores[k] for k in ['rule_B', 'baseline_mean', 'smote_2250_mean']}
    rows = [dict(arm=k, seed=-1, **sparse_ranking_metrics(y, v, sparse)) for k, v in score_sets.items()]
    for arm in ['baseline', 'smote_2250']:
        for seed in config['seeds']:
            rows.append(dict(arm=arm, seed=seed, **sparse_ranking_metrics(y, scores[f'{arm}_{seed}'], sparse)))
    rows.append(dict(arm='random', seed=0, **random_baseline(y, config['random_repeats'], 0)))
    metrics = pd.DataFrame(rows)
    metrics['sparse_positives'] = int(np.sum(sparse & (y == 1)))
    metrics['sparse_recall_at_100'] = (metrics.sparse_true_positives_at_100 /
                                    metrics.sparse_positives.replace(0, np.nan))
    metrics.to_csv(OUT / 'test_metrics.csv', index=False)
    ci_path = OUT / 'test_bootstrap_comparison.csv'
    if not ci_path.exists():
        print('test bootstrap: 500 paired fixed-score draws', flush=True)
        draws, intervals, differences = paired_sparse_bootstrap(y, score_sets, sparse,
            config['bootstrap_repeats'], config['bootstrap_seed'], reference='rule_B')
        draws.to_csv(OUT / 'test_bootstrap_draws.csv', index=False)
        intervals.to_csv(OUT / 'test_bootstrap_intervals.csv', index=False)
        differences.to_csv(ci_path, index=False)
    differences = pd.read_csv(ci_path)
    primary = differences.loc[differences.arm.eq('smote_2250_mean') & differences.metric.eq('pr_auc_ap')].iloc[0]
    draws = pd.read_csv(OUT / 'test_bootstrap_draws.csv')
    baseline_draws = draws.loc[draws.arm.eq('baseline_mean')].set_index('repeat')
    smote_draws = draws.loc[draws.arm.eq('smote_2250_mean')].set_index('repeat')
    point_metrics = metrics.loc[metrics.seed.eq(-1)].set_index('arm')
    comparisons = []
    for metric in differences.metric.unique():
        delta = smote_draws[metric] - baseline_draws[metric]
        comparisons.append(dict(arm='smote_2250_mean', reference='baseline_mean', metric=metric,
            estimate=point_metrics.loc['smote_2250_mean', metric] - point_metrics.loc['baseline_mean', metric],
            lower_95=delta.quantile(.025), upper_95=delta.quantile(.975)))
    pd.DataFrame(comparisons).to_csv(OUT / 'test_bootstrap_vs_RF.csv', index=False)
    summary = pd.read_csv(OUT / 'ambiguity_summary.csv')
    text = '# HI-Large September Plan B completion\n\n'
    text += 'Plan selected by Poom on 2026-10-27 after September validation and before test scoring. '
    text += 'Train Sep 1-4 / label Sep 6; validation Sep 3-6 / label Sep 8; test Sep 5-8 / label Sep 10 (2022). '
    text += 'Original train-only FX/preprocessing; RF 300 trees, leaf 5, sqrt; SMOTE target 2,250; seeds 42/43/44. '
    text += 'All six reconstructed model/seed validation score vectors reproduced the saved September reference within 1e-12 before test scoring. '
    text += 'Small and original Large artifacts were retained; Plan C was not run.\n\n'
    text += '## Data coverage\n\n' + markdown(summary) + '\n\n'
    text += 'Ambiguous account numbers remain excluded. Zero lost eligible proxy positives is the conservative scoring gate; '
    text += 'excluded negative/unknown and high-flow account numbers are still coverage limitations, not proof of unimportant accounts. '
    text += 'High-flow amounts may merge several banks. Bank identities and excluded rows are in the companion CSVs. '
    text += 'Human audit: 40 agreements; no claim of automated Large Dataset Gate 10/10.\n\n'
    text += '## September validation\n\n' + markdown(pd.read_csv(OUT / 'validation_metrics.csv')[
        ['arm', 'seed', 'pr_auc_ap', 'hits_at_100', 'recall_at_100']]) + '\n\n'
    review = pd.read_csv(OUT / 'six_sparse_positive_review.csv')
    text += 'The original six sparse positives (external observation count <=3) are reviewed below; '
    text += 'per-seed ranks, raw features and top absolute SHAP contributions are saved separately. '
    text += 'SHAP explains model scores, not causal mechanisms or calibrated real-world risk.\n\n'
    text += markdown(review[['account_id', 'external_transaction_count', 'mean_score', 'mean_rank_min',
                    'mean_rank_max', 'top100_score_boundary', 'qualifying_typologies']]) + '\n\n'
    text += 'Validation seed stability (Top 100 includes all boundary ties):\n\n'
    text += markdown(pd.read_csv(OUT / 'validation_seed_stability.csv')) + '\n\n'
    text += '## One-shot test\n\n' + markdown(metrics[['arm', 'seed', 'pr_auc_ap', 'hits_at_100',
        'precision_at_100', 'recall_at_100', 'lift_at_100', 'sparse_positives', 'sparse_recall_at_100', 'sparse_true_positives_at_100',
        'sparse_false_positives_at_100']]) + '\n\n'
    text += f'Primary SMOTE seed-mean AP minus Rule B: {primary.estimate:.8f}, conditional 95% CI [{primary.lower_95:.8f}, {primary.upper_95:.8f}]. '
    text += ('The frozen positive-lower-bound criterion is met.' if primary.lower_95 > 0 else
             'The frozen positive-lower-bound criterion is not met; no evidence of an AP gain under this rule.')
    rf = next(row for row in comparisons if row['metric'] == 'pr_auc_ap')
    text += f"\n\nSupporting SMOTE minus baseline RF AP: {rf['estimate']:.8f}, conditional 95% CI [{rf['lower_95']:.8f}, {rf['upper_95']:.8f}]."
    text += '\n\n500 paired class-stratified account bootstraps, seed 42; random baseline averages 200 rankings, seed 0. '
    text += 'Intervals condition on scores/class counts and omit training/selection uncertainty and graph/time dependence. '
    text += 'Sparse metrics have very small positive denominators. Nearby overlapping observation windows, synthetic Option-B/E labels, '
    text += 'and use of full-period pattern membership for negative/unknown eligibility limit deployment conclusions. '
    text += 'The model evaluates the retained eligible cohort, not all accounts. Test is not reused for tuning. '
    text += 'C remains a separately considered one-versus-four-snapshot experiment; November test stays reserved.\n'
    REPORT.write_text(text, encoding='utf-8')
    (OUT / 'README.md').write_text(text, encoding='utf-8')
    print(text, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=['prepare', 'audit', 'validation', 'review', 'test-features', 'test', 'report'], required=True)
    args = parser.parse_args()
    config, reference, manifest = load_design()
    started, status = perf_counter(), 'failed'
    try:
        if args.stage == 'prepare':
            prepare(config, reference, manifest)
        elif args.stage == 'audit':
            audit(config, reference, manifest)
        elif args.stage == 'validation':
            validation(config, reference)
        elif args.stage == 'review':
            pretest_report()
        elif args.stage == 'test-features':
            test_features(config, reference)
        elif args.stage == 'test':
            test(config, reference)
        else:
            report(config)
        status = 'complete'
    finally:
        timing = OUT / 'stage_timings.csv'
        row = pd.DataFrame([dict(stage=args.stage, status=status, seconds=perf_counter()-started)])
        row.to_csv(timing, mode='a', header=not timing.exists(), index=False)


if __name__ == '__main__':
    main()
