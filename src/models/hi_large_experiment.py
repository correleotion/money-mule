"""Bounded-memory HI-Large validation experiment; raw data stay outside the result pack.

Stages: audit, prepare, features, evaluate. Run with the project Python using -m.
Prepare may follow an active Kaggle download, but verifies exact byte count and
waits for its completion marker to disappear before committing its manifest.
"""
import argparse
from collections import Counter
import hashlib
import io
import itertools
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd
import shap
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import yaml

from src.data.parse_patterns import TRANS_COLUMNS, parse_patterns, typology_counts
from src.data.run_eda import _review_sample, _render_attempt
from src.evaluation.baselines import random_baseline, rule_baseline
from src.evaluation.error_analysis import attach_horizon_typologies
from src.evaluation.metrics import ranking_metrics
from src.features.transaction import transaction_features
from src.features.temporal_behavior import temporal_behavior_features
from src.labels.build_proxy import attempts_without_self_transfers, qualifying_events
from src.labels.snapshot import build_snapshot_labels
from src.models.preprocessing import FEATURE_SETS
from src.models.train import resample_training
from src.models.tree_baselines import make_model

OUT = Path('data/processed/hi_large_experiment')
WORK = Path('data/interim/hi_large_experiment')
RAW = Path('data/raw')


def bucket(accounts, count):
    return (pd.util.hash_pandas_object(accounts, index=False) % count).to_numpy()


def audit(attempts, events):
    directory = OUT / 'human_audit'
    directory.mkdir(exist_ok=True)
    destination = directory / 'human_audit_sample.csv'
    if destination.exists():
        old = pd.read_csv(destination).fillna('')
        review_columns = ['reviewer_agrees_yes_no', 'reviewer_corrected_intermediaries',
                          'reviewer_name', 'review_date', 'notes']
        if old[review_columns].apply(lambda column: column.astype(str).str.strip().ne('')).any().any():
            raise ValueError('Audit contains human review; refusing to overwrite')
    samples = _review_sample(attempts)
    assert len(samples) == 40 and len({i for i, _ in samples}) == 40
    assert Counter(a.typology for _, a in samples) == {t: 5 for t in typology_counts(attempts)}
    rows, transactions = [], []
    for sequence, (attempt_id, attempt) in enumerate(samples, 1):
        suggested = set(events.loc[events.attempt_id.eq(attempt_id), 'account_id'])
        image = f'audit_{sequence:02d}_{attempt.typology.lower()}_{attempt_id}.png'
        _render_attempt(attempt_id, attempt, suggested, directory / image)
        rows.append(dict(sample_number=sequence, attempt_id=attempt_id,
                         typology=attempt.typology, transaction_count=attempt.n_transactions,
                         account_count=len(attempt.accounts),
                         option_b_intermediary_accounts='|'.join(sorted(suggested)),
                         diagram=image, reviewer_agrees_yes_no='',
                         reviewer_corrected_intermediaries='', reviewer_name='',
                         review_date='', notes=''))
        transactions.append(attempt.transactions.assign(attempt_id=attempt_id))
    pd.DataFrame(rows).to_csv(destination, index=False)
    pd.concat(transactions).to_csv(directory / 'sample_transactions.csv', index=False)
    events.loc[events.attempt_id.isin([i for i, _ in samples])].to_csv(
        directory / 'qualification_evidence.csv', index=False)
    (directory / 'README.md').write_text(
        '# HI-Large human review\n\n40 unsigned attempts, five per typology, sampled across '
        'transaction-count quantiles including endpoints, as in Small.\n'
        'Option B suggestions exclude self-transfers (Option E). Red nodes are suggestions, '
        'not confirmed money mules. RANDOM/BIPARTITE can correctly have no red nodes.\n'
        'Full account/bank IDs, timestamps, amounts and currencies are in sample_transactions.csv; '
        'diagram labels show only the last eight account characters. Qualification evidence may '
        'refer to an outflow in another attempt. Review every suggestion against the evidence, '
        'then fill the reviewer fields; nothing here is human sign-off.\n', encoding='utf-8')
    print('audit: 40 unsigned attempts, 40 PNGs', flush=True)
    ownership = pd.read_csv(RAW / 'HI-Large_accounts.csv', dtype=str)
    grouped = ownership.groupby('Account Number')['Bank ID'].nunique()
    ambiguous = set(grouped.index[grouped.gt(1)])
    details = ownership.loc[ownership['Account Number'].isin(ambiguous)].copy()
    details['ever_option_b_positive'] = details['Account Number'].isin(set(events.account_id))
    details['in_any_attempt'] = details['Account Number'].isin(
        {account for attempt in attempts for account in attempt.accounts})
    details.to_csv(OUT / 'ownership_ambiguous_bank_accounts.csv', index=False)
    summary = dict(ownership_rows=len(ownership), unique_account_numbers=len(grouped),
                   ambiguous_account_numbers=len(ambiguous),
                   ambiguous_ever_option_b_positive=int(details.loc[
                       details.ever_option_b_positive, 'Account Number'].nunique()),
                   ambiguous_in_any_attempt=int(details.loc[
                       details.in_any_attempt, 'Account Number'].nunique()),
                   note='Ownership ambiguity only; snapshot eligibility and transaction-derived ambiguity '
                        'are audited separately. A positive account number does not make every bank pair positive.')
    (OUT / 'ownership_ambiguity_summary.json').write_text(json.dumps(summary, indent=2))
    sampled_ids = [i for i, _ in samples]
    selected_events = events.loc[events.account_id.isin(ambiguous) | events.attempt_id.isin(sampled_ids)]
    outflows = pd.concat([a.transactions.assign(outflow_attempt_id=i)
                          for i, a in enumerate(attempts)], ignore_index=True)
    outflows = outflows.loc[outflows['From Account'].isin(selected_events.account_id.unique())]
    evidence = selected_events.merge(outflows, left_on=['account_id', 'qualified_at'],
                                    right_on=['From Account', 'Timestamp'], how='left',
                                    validate='many_to_many')
    if evidence['From Bank'].isna().any():
        raise ValueError('Missing bank-specific outflow for an ambiguous positive')
    evidence.loc[evidence.account_id.isin(ambiguous)].to_csv(
        OUT / 'ambiguous_positive_qualification_evidence.csv', index=False)
    evidence.loc[evidence.attempt_id.isin(sampled_ids)].to_csv(
        directory / 'qualification_outflow_transactions.csv', index=False)
    print(summary, flush=True)


def transaction_chunks(path, expected_bytes, block_bytes=24 * 1024**2):
    """Read complete CSV lines only, even when Kaggle is still appending bytes."""
    digest, pending, first, read = hashlib.sha256(), b'', True, 0
    last_progress = time.monotonic()
    with path.open('rb') as source:
        while True:
            block = source.read(block_bytes)
            if not block:
                marker = path.with_name(path.name + '.kaggle-partial')
                if marker.exists():
                    if time.monotonic() - last_progress > 300:
                        raise TimeoutError('Kaggle download has not advanced for five minutes')
                    time.sleep(1)
                    continue
                if read != expected_bytes:
                    raise ValueError(f'Incomplete raw file: {read} != {expected_bytes}')
                if pending:
                    yield pd.read_csv(io.BytesIO(pending), names=TRANS_COLUMNS, dtype=str)
                break
            read += len(block)
            last_progress = time.monotonic()
            digest.update(block)
            pending += block
            end = pending.rfind(b'\n')
            if end < 0:
                continue
            complete, pending = pending[:end + 1], pending[end + 1:]
            frame = pd.read_csv(io.BytesIO(complete), header=0 if first else None,
                                names=TRANS_COLUMNS, dtype=str)
            first = False
            yield frame
    (WORK / 'raw_sha256.txt').write_text(digest.hexdigest() + '\n')


def prepare(config):
    settings = {key: config[key] for key in ['dataset', 'transaction_bytes', 'snapshots', 'partitions']}
    if (WORK / 'prepared.json').exists():
        saved = json.loads((WORK / 'prepared.json').read_text())
        if (saved.get('preparation_config') != settings
                or (RAW / 'HI-Large_Trans.csv').stat().st_size != config['transaction_bytes']):
            raise ValueError('Prepared cache does not match the raw file/config; inspect before reusing')
        print('prepare: existing completed manifest; reuse it', flush=True)
        return
    if any(WORK.glob('part_*.csv.gz')):
        raise ValueError('Incomplete prior partitions exist; inspect before retrying')
    days, pairs, fx = Counter(), set(), []
    rows, missing = 0, Counter()
    snapshots = config['snapshots']
    for index, frame in enumerate(transaction_chunks(
            RAW / 'HI-Large_Trans.csv', config['transaction_bytes'])):
        rows += len(frame)
        missing.update(frame.isna().sum().to_dict())
        if frame.isna().any().any():
            raise ValueError(f'Missing raw values in chunk {index}')
        frame.Timestamp = pd.to_datetime(frame.Timestamp, format='%Y/%m/%d %H:%M')
        days.update(frame.Timestamp.dt.strftime('%Y-%m-%d').value_counts().to_dict())
        for bank, account in [('From Bank', 'From Account'), ('To Bank', 'To Account')]:
            pairs.update(frame[[bank, account]].drop_duplicates().itertuples(index=False, name=None))
        for amount in ['Amount Paid', 'Amount Received']:
            frame[amount] = pd.to_numeric(frame[amount], errors='raise')
            if not np.isfinite(frame[amount]).all() or frame[amount].lt(0).any():
                raise ValueError(f'Invalid {amount}')
        training = frame.loc[frame.Timestamp.between(
            snapshots['train']['observation_start'], snapshots['train']['observation_end'])]
        cross = training.loc[training['Payment Currency'].ne(training['Receiving Currency'])]
        for base, other, numerator, denominator in [
            ('Receiving Currency', 'Payment Currency', 'Amount Received', 'Amount Paid'),
            ('Payment Currency', 'Receiving Currency', 'Amount Paid', 'Amount Received')]:
            selected = cross.loc[cross[base].eq('US Dollar')]
            if selected[denominator].le(0).any():
                raise ValueError('Invalid FX denominator')
            fx.append(pd.DataFrame({'currency': selected[other],
                                    'rate': selected[numerator] / selected[denominator]}))
        in_observation = pd.Series(False, index=frame.index)
        for snapshot in snapshots.values():
            in_observation |= frame.Timestamp.between(snapshot['observation_start'], snapshot['observation_end'])
        observed = frame.loc[in_observation].drop(columns='Is Laundering')
        left, right = (bucket(observed[c], config['partitions'])
                       for c in ['From Account', 'To Account'])
        for part in np.union1d(left, right):
            selected = observed.loc[(left == part) | (right == part)]
            path = WORK / f'part_{part:02d}.csv.gz'
            selected.to_csv(path, mode='a', header=not path.exists(), index=False,
                            compression={'method': 'gzip', 'compresslevel': 1})
        if index % 10 == 0:
            print(f'prepare: {rows:,} rows; {len(pairs):,} bank/account pairs', flush=True)
    pairs = pd.DataFrame(sorted(pairs), columns=['bank', 'account'])
    pairs.to_csv(WORK / 'bank_account_pairs.csv.gz', index=False)
    rates = pd.concat(fx).groupby('currency').rate.median()
    rates['US Dollar'] = 1.
    if not np.isfinite(rates).all() or rates.le(0).any():
        raise ValueError('Invalid fitted FX rates')
    rates.to_csv(OUT / 'train_fx_rates.csv')
    pd.DataFrame(sorted(days.items()), columns=['date', 'transaction_rows']).to_csv(
        OUT / 'daily_activity.csv', index=False)
    (WORK / 'prepared.json').write_text(json.dumps(dict(
        rows=rows, missing=dict(missing), bank_account_pairs=len(pairs),
        preparation_config=settings,
        raw_sha256=(WORK / 'raw_sha256.txt').read_text().strip()), indent=2))


def features(config, attempts, events):
    if not (WORK / 'prepared.json').exists():
        raise ValueError('Run prepare successfully first')
    settings = {key: config[key] for key in ['dataset', 'transaction_bytes', 'snapshots', 'partitions']}
    if json.loads((WORK / 'prepared.json').read_text()).get('preparation_config') != settings:
        raise ValueError('Prepared partitions do not match the current config')
    pairs = pd.read_csv(WORK / 'bank_account_pairs.csv.gz', dtype=str)
    counts = pairs.groupby('account').bank.nunique()
    ambiguous = set(counts.index[counts.gt(1)])
    attempt_accounts = {account for attempt in attempts for account in attempt.accounts}
    qualified_accounts = set(events.account_id)
    exclusions = pairs.loc[pairs.account.isin(ambiguous)].groupby('account').bank.agg('|'.join).reset_index()
    exclusions['in_any_attempt'] = exclusions.account.isin(attempt_accounts)
    exclusions['ever_option_b_positive'] = exclusions.account.isin(qualified_accounts)
    exclusions.to_csv(OUT / 'excluded_ambiguous_accounts.csv', index=False)
    rates = pd.read_csv(OUT / 'train_fx_rates.csv', index_col=0).iloc[:, 0]
    source_files = [Path(__file__), Path('src/features/transaction.py'), Path('src/features/temporal_behavior.py'),
                    Path('src/labels/snapshot.py'), Path('src/labels/build_proxy.py'), Path('src/data/currency.py'),
                    RAW / 'HI-Large_Patterns.txt', WORK / 'prepared.json']
    signature = hashlib.sha256(b''.join(path.read_bytes() for path in source_files)).hexdigest()
    tables, excluded = {s: [] for s in config['snapshots']}, []
    for part in range(config['partitions']):
        path = WORK / f'part_{part:02d}.csv.gz'
        if not path.exists():
            continue
        cache_path = WORK / f'features_part_{part:02d}.pkl'
        if cache_path.exists():
            cached = pd.read_pickle(cache_path)
            if cached['signature'] == signature:
                for name, table in cached['tables'].items():
                    tables[name].append(table)
                excluded.extend(cached['excluded'])
                print(f'features: reused partition {part + 1}/{config["partitions"]}', flush=True)
                continue
        part_tables, part_excluded = {}, []
        transactions = pd.read_csv(path, dtype={c: str for c in TRANS_COLUMNS[1:5]})
        transactions.Timestamp = pd.to_datetime(transactions.Timestamp)
        for name, snapshot in config['snapshots'].items():
            before = build_snapshot_labels(transactions, events, attempt_accounts, snapshot)
            own = bucket(before.account_id, config['partitions']) == part
            before = before.loc[own]
            trans = transaction_features(transactions, snapshot, rates).reindex(before.account_id)
            lost = before.loc[before.account_id.isin(ambiguous)].copy()
            lost = lost.merge(trans[['inbound_txn_count', 'outbound_txn_count', 'abs_total_flow',
                                     'self_transfer_count']], left_on='account_id', right_index=True,
                              validate='one_to_one')
            lost['snapshot'] = name
            excluded.append(lost)
            part_excluded.append(lost)
            labels = before.loc[~before.account_id.isin(ambiguous)]
            if labels.empty:
                continue
            trans = trans.reindex(labels.account_id)
            temporal = temporal_behavior_features(transactions, snapshot, rates,
                                                  account_ids=set(labels.account_id))
            window = transactions.loc[transactions.Timestamp.between(
                snapshot['observation_start'], snapshot['observation_end'])]
            window = window.loc[window['From Account'].ne(window['To Account'])]
            # Only counterparties are needed for rule B; no whole-population graph allocation.
            sides = pd.concat([
                window[['From Account', 'To Bank', 'To Account']].set_axis(['account', 'bank', 'cp'], axis=1),
                window[['To Account', 'From Bank', 'From Account']].set_axis(['account', 'bank', 'cp'], axis=1)])
            degree = sides.drop_duplicates().groupby('account').size().rename('unique_all_counterparties')
            table = labels.merge(trans.join(temporal).join(degree),
                                 left_on='account_id', right_index=True, validate='one_to_one')
            assert len(table) == len(labels) and table.inbound_txn_count.notna().all()
            tables[name].append(table)
            part_tables[name] = table
        pd.to_pickle(dict(signature=signature, tables=part_tables, excluded=part_excluded), cache_path)
        print(f'features: partition {part + 1}/{config["partitions"]}', flush=True)
    lost = pd.concat(excluded, ignore_index=True)
    summary = []
    for name, pieces in tables.items():
        table = pd.concat(pieces, ignore_index=True).sort_values('account_id').reset_index(drop=True)
        assert not table.account_id.duplicated().any() and set(table.label) == {0, 1}
        table.to_pickle(WORK / f'{name}_features.pkl')
        removed = lost.loc[lost.snapshot.eq(name)]
        flow_threshold = table.abs_total_flow.quantile(.99)
        high_flow = lost.snapshot.eq(name) & lost.abs_total_flow.ge(flow_threshold)
        lost.loc[lost.snapshot.eq(name), 'included_population_p99_flow'] = flow_threshold
        lost.loc[lost.snapshot.eq(name), 'high_flow_vs_included_p99'] = high_flow
        horizon = events.loc[events.qualified_at.between(pd.Timestamp(config['snapshots'][name]['label_start']),
                                                       pd.Timestamp(config['snapshots'][name]['label_end']))]
        summary.append(dict(snapshot=name, rows=len(table), positives=int(table.label.sum()),
                            ambiguous_account_numbers=len(ambiguous),
                            excluded_eligible_rows=len(removed),
                            excluded_eligible_positives=int(removed.label.sum()),
                            excluded_high_flow_accounts=int(high_flow.sum()),
                            excluded_horizon_qualified=len(set(horizon.account_id) & ambiguous)))
    lost.to_csv(OUT / 'excluded_snapshot_eligible_accounts.csv', index=False)
    pd.DataFrame(summary).to_csv(OUT / 'population_summary.csv', index=False)


def ranks(scores):
    values = pd.Series(scores)
    return values.rank(ascending=False, method='min').to_numpy(), values.rank(ascending=False, method='max').to_numpy()


def evaluate(config, events):
    train, validation = [pd.read_pickle(WORK / f'{name}_features.pkl') for name in ['train', 'validation']]
    print(f'evaluate: train {len(train):,}/{int(train.label.sum())} positives; '
          f'validation {len(validation):,}/{int(validation.label.sum())} positives', flush=True)
    columns = FEATURE_SETS[config['feature_set']]
    pipeline = make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True), StandardScaler())
    X = pipeline.fit_transform(train[columns])
    V = pipeline.transform(validation[columns])
    assert np.isfinite(X).all() and np.isfinite(V).all()
    y, vy = train.label.to_numpy(), validation.label.to_numpy()
    ks = (25, 50, 100)
    metrics = [dict(model='rule_B', seed=-1, **rule_baseline(validation, 'unique_all_counterparties')),
               dict(model='random', seed=0, **random_baseline(vy, config['random_repeats'], 0))]
    print('evaluate: rule B and random baselines complete', flush=True)
    settings = yaml.safe_load(Path('configs/tree_baselines.yml').read_text())
    scores = {'rule_B': validation.unique_all_counterparties.to_numpy()}
    pd.DataFrame(metrics).to_csv(OUT / 'validation_metrics.csv', index=False)
    positives, attributions, base_values = [], [], []
    for seed in config['seeds']:
        if int(y.sum()) >= config['smote_target']:
            raise ValueError('Large positives exceed frozen SMOTE target; choose an explicit experiment arm')
        sampled_X, sampled_y = resample_training(X, y, 'smote', config['smote_target'], seed)
        print(f'evaluate: fitting seed {seed}', flush=True)
        model = make_model('random_forest', settings, seed, 1).fit(sampled_X, sampled_y)
        score = model.predict_proba(V)[:, 1]
        scores[f'seed_{seed}'] = score
        metrics.append(dict(model='E3_RF_SMOTE2250', seed=seed, **ranking_metrics(vy, score, ks)))
        minimum, maximum = ranks(score)
        positive = validation.loc[validation.label.eq(1)].copy()
        select = vy == 1
        positive['seed'], positive['score'] = seed, score[select]
        positive['rank_min'], positive['rank_max'] = minimum[select], maximum[select]
        boundary = np.sort(score)[-config['review_k']]
        positive['top100_boundary_score'] = boundary
        positive['outside_top100'] = positive.rank_min.gt(config['review_k'])
        positive['sparse'] = (positive.inbound_txn_count + positive.outbound_txn_count).le(
            config['sparse_max_external_transactions'])
        positive['reason_fact'] = np.where(positive.outside_top100,
            'At least 100 accounts have a strictly higher model score',
            'Inside Top 100 or tied across its boundary')
        explainer = shap.TreeExplainer(model)
        contributions = explainer.shap_values(V[select])
        contributions = contributions[..., 1] if contributions.ndim == 3 else contributions
        np.testing.assert_allclose(contributions.sum(axis=1) + explainer.expected_value[1],
                                   score[select], atol=1e-5)
        attributions.append(contributions)
        base_values.append(float(explainer.expected_value[1]))
        positive['main_features_shap'] = [
            '|'.join(f'{columns[j]}={row[columns[j]]:.6g}; shap={contributions[i,j]:+.6g}'
                     for j in np.argsort(-np.abs(contributions[i]))[:3])
            for i, (_, row) in enumerate(positive.iterrows())]
        positive['score_suppressing_features_shap'] = [
            '|'.join(f'{columns[j]}={row[columns[j]]:.6g}; shap={contributions[i,j]:+.6g}'
                     for j in np.argsort(contributions[i])[:3] if contributions[i, j] < 0)
            for i, (_, row) in enumerate(positive.iterrows())]
        positives.append(positive)
        print(f'evaluate seed {seed}: {metrics[-1]}', flush=True)
        pd.DataFrame(metrics).to_csv(OUT / 'validation_metrics.csv', index=False)
        np.savez_compressed(OUT / 'validation_scores.npz', account_ids=validation.account_id.to_numpy(dtype=str),
                            y=vy.astype('int8'), **scores)
        del model, explainer, sampled_X, sampled_y
    positive = pd.concat(positives, ignore_index=True)
    snapshot = config['snapshots']['validation']
    details = attach_horizon_typologies(validation.loc[validation.label.eq(1)].copy(), events,
                                       snapshot['label_start'], snapshot['label_end'])
    assert details.account_id.tolist() == validation.loc[validation.label.eq(1), 'account_id'].tolist()
    positive = positive.merge(details[['account_id', 'qualifying_typologies', 'horizon_attempt_count']],
                              on='account_id', validate='many_to_one')
    positive.to_csv(OUT / 'positive_error_analysis.csv', index=False)
    positive.loc[positive['sparse'] & positive.outside_top100].to_csv(OUT / 'sparse_missed_positives.csv', index=False)
    positive.groupby(['seed', 'outside_top100']).agg(
        positive_accounts=('account_id', 'size'),
        median_inbound_count=('inbound_txn_count', 'median'),
        median_outbound_count=('outbound_txn_count', 'median'),
        median_recent_change=('recent_vs_earlier_window_change', 'median'),
        median_active_days=('active_days_share', 'median'),
        median_score=('score', 'median')).to_csv(OUT / 'positive_capture_summary.csv')
    scores['seed_mean'] = np.mean([scores[f'seed_{s}'] for s in config['seeds']], axis=0)
    metrics.append(dict(model='E3_RF_SMOTE2250_seed_mean', seed=-1,
                        **ranking_metrics(vy, scores['seed_mean'], ks)))
    pd.DataFrame(metrics).to_csv(OUT / 'validation_metrics.csv', index=False)
    minimum, maximum = ranks(scores['seed_mean'])
    mean_ranks = details.copy()
    mean_ranks['score'] = scores['seed_mean'][vy == 1]
    mean_ranks['rank_min'], mean_ranks['rank_max'] = minimum[vy == 1], maximum[vy == 1]
    mean_ranks['outside_top100'] = mean_ranks.rank_min.gt(config['review_k'])
    mean_ranks['sparse'] = (mean_ranks.inbound_txn_count + mean_ranks.outbound_txn_count).le(
        config['sparse_max_external_transactions'])
    mean_shap = np.mean(attributions, axis=0)
    np.testing.assert_allclose(mean_shap.sum(axis=1) + np.mean(base_values),
                               mean_ranks.score, atol=1e-5)
    mean_ranks['main_features_shap'] = [
        '|'.join(f'{columns[j]}={row[columns[j]]:.6g}; shap={mean_shap[i,j]:+.6g}'
                 for j in np.argsort(-np.abs(mean_shap[i]))[:3])
        for i, (_, row) in enumerate(mean_ranks.iterrows())]
    mean_ranks['score_suppressing_features_shap'] = [
        '|'.join(f'{columns[j]}={row[columns[j]]:.6g}; shap={mean_shap[i,j]:+.6g}'
                 for j in np.argsort(mean_shap[i])[:3] if mean_shap[i,j] < 0)
        for i, (_, row) in enumerate(mean_ranks.iterrows())]
    mean_ranks.to_csv(OUT / 'positive_seed_mean_ranks.csv', index=False)
    mean_ranks.loc[mean_ranks['sparse'] & mean_ranks.outside_top100].to_csv(
        OUT / 'sparse_missed_seed_mean.csv', index=False)
    per_account = positive.pivot(index='account_id', columns='seed', values=['rank_min', 'rank_max', 'score'])
    per_account.columns = [f'{field}_seed_{seed}' for field, seed in per_account.columns]
    per_account['possible_top100_seed_count'] = positive.assign(
        possible=positive.rank_min.le(config['review_k'])).groupby('account_id').possible.sum()
    per_account['certain_top100_seed_count'] = positive.assign(
        certain=positive.rank_max.le(config['review_k'])).groupby('account_id').certain.sum()
    per_account['score_seed_sd'] = positive.groupby('account_id').score.std()
    per_account.to_csv(OUT / 'positive_seed_stability.csv')
    np.savez_compressed(OUT / 'positive_shap.npz', account_ids=mean_ranks.account_id.to_numpy(dtype=str),
                        feature_names=np.array(columns), seeds=np.array(config['seeds']),
                        expected_values=np.array(base_values), values=np.stack(attributions))
    stability = []
    for a, b in itertools.combinations(config['seeds'], 2):
        sa, sb = scores[f'seed_{a}'], scores[f'seed_{b}']
        ca, cb = sa >= np.sort(sa)[-100], sb >= np.sort(sb)[-100]
        stability.append(dict(seed_a=a, seed_b=b,
                              spearman_rank=pd.Series(sa).corr(pd.Series(sb), method='spearman'),
                              top100_with_ties_a=int(ca.sum()), top100_with_ties_b=int(cb.sum()),
                              overlap_with_ties=int((ca & cb).sum()),
                              jaccard_with_ties=float((ca & cb).sum() / (ca | cb).sum())))
    pd.DataFrame(stability).to_csv(OUT / 'seed_stability.csv', index=False)
    pd.DataFrame({'account_id': validation.account_id, 'label': vy,
                  **{k: v for k, v in scores.items()}}).to_csv(OUT / 'validation_scores.csv.gz', index=False)
    np.savez_compressed(OUT / 'validation_scores.npz', account_ids=validation.account_id.to_numpy(dtype=str),
                        y=vy.astype('int8'), **scores)
    (OUT / 'metadata.json').write_text(json.dumps(dict(
        config=config, model=settings['random_forest'], test_evaluated=False,
        random_note='Mean of 200 complete uniform random rankings; SD is not a confidence interval',
        explanation_note='Tree SHAP class-1 contributions with tree-path-dependent background, '
                         'as in the Small explanation pipeline. Correlated-feature attribution is not causal; '
                         'the model score is not a calibrated real-world risk probability.',
        exclusion_note='Excluded snapshot rows use account-number eligibility before ambiguity removal; '
                       'flow totals combine bank identities and only flag candidates for review. '
                       'Positive account-number losses are not confirmed bank-specific positive losses.',
        unverified_prior_counts={'sparse_misses': 6, 'excluded_accounts': 16496},
        raw=json.loads((WORK / 'prepared.json').read_text())), indent=2))


def main():
    global OUT, WORK
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=['audit', 'prepare', 'features', 'evaluate'], required=True)
    parser.add_argument('--config', type=Path, default=Path('configs/hi_large_experiment.yml'))
    parser.add_argument('--output-dir', type=Path, default=OUT)
    parser.add_argument('--work-dir', type=Path, default=WORK)
    args = parser.parse_args()
    OUT, WORK = args.output_dir, args.work_dir
    OUT.mkdir(parents=True, exist_ok=True)
    WORK.mkdir(parents=True, exist_ok=True)
    config = yaml.safe_load(args.config.read_text())
    if args.stage == 'evaluate' and len(config.get('train_names', ['train'])) > 1:
        raise ValueError('Use src.models.hi_large_calendar for the multi-snapshot comparison')
    if args.stage == 'prepare':
        prepare(config)
        return
    attempts = parse_patterns(str(RAW / 'HI-Large_Patterns.txt'))
    events = qualifying_events(attempts_without_self_transfers(attempts))
    events.to_csv(WORK / 'qualification_events.csv', index=False)
    if args.stage == 'audit':
        audit(attempts, events)
    elif args.stage == 'features':
        features(config, attempts, events)
    else:
        evaluate(config, events)


if __name__ == '__main__':
    main()
