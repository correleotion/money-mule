"""Calendar feature partitions retain identities, cutoffs and role exclusions."""
from copy import deepcopy
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import yaml

import src.models.hi_large_calendar_data as data
from src.data.parse_patterns import TRANS_COLUMNS
from src.features.transaction import transaction_features
from src.features.temporal_behavior import temporal_behavior_features


def test_calendar_extraction_does_not_include_reserved_test_observation(tmp_path, monkeypatch):
    import src.models.hi_large_september as extractor
    from test_hi_medium_notebook import raw_row, write_transactions
    from test_hi_large_september import audit_fixture
    raw = tmp_path / 'data/raw'
    raw.mkdir(parents=True)
    source = raw / 'HI-Large_Trans.csv'
    rows = [raw_row('2022/08/31 01:00', 'train_source', 'train_target'),
            raw_row('2022/10/30 01:00', 'reserved_source', 'reserved_target'),
            raw_row('2022/11/04 01:00', 'reserved_label_source', 'reserved_label_target')]
    write_transactions(source, rows)
    audit_fixture(tmp_path, monkeypatch, source, rows)
    config = yaml.safe_load(Path('configs/hi_large_calendar.yml').read_text())
    config.update(partitions=2, transaction_bytes=source.stat().st_size)
    work, out = tmp_path / 'work', tmp_path / 'out'
    out.mkdir()
    monkeypatch.setattr(extractor, 'PREP', work)
    monkeypatch.setattr(extractor, 'OUT', out)
    monkeypatch.chdir(tmp_path)
    manifest = {'raw_rows': len(rows), 'inputs': {source.name: {'sha256': extractor.digest(source)}}}
    extractor.prepare(config, tmp_path, manifest)
    observed = pd.concat([extractor.partition(p) for p in work.glob('part_*.csv.gz')])
    assert set(observed['From Account']) == {'train_source'}
    assert observed.Timestamp.max() < pd.Timestamp(config['reserved_test']['observation_start'])


def test_partition_matches_direct_features_and_excludes_ambiguous_ids(tmp_path, monkeypatch):
    config = yaml.safe_load(Path('configs/hi_large_calendar.yml').read_text())
    config['partitions'] = 2
    rows, events = [], []
    for name, snapshot in config['snapshots'].items():
        start = pd.Timestamp(snapshot['observation_start'])
        for account in ['positive', 'negative', 'ambiguous']:
            rows += [[start + pd.Timedelta(hours=1), '001', 'source', '001', account, 100., 'US Dollar', 100., 'US Dollar', 'ACH'],
                     [start + pd.Timedelta(hours=2), '001', account, '001', 'destination', 75., 'US Dollar', 75., 'US Dollar', 'ACH']]
        events += [dict(account_id=account, qualified_at=pd.Timestamp(snapshot['label_start']))
                   for account in ['positive', 'ambiguous']]
    # Neither outside-window transaction may affect features or eligibility.
    rows += [[pd.Timestamp('2022-11-04'), '001', 'future_only', '001', 'positive', 1e12,
              'US Dollar', 1e12, 'US Dollar', 'ACH']]
    transactions = pd.DataFrame(rows, columns=TRANS_COLUMNS[:-1])
    work, prep, out = tmp_path / 'work', tmp_path / 'prep', tmp_path / 'out'
    for path in [work, prep, out]:
        path.mkdir()
    configuration = tmp_path / 'config.yml'
    configuration.write_text(yaml.safe_dump(config))
    monkeypatch.setattr(data, 'CONFIG', configuration)
    monkeypatch.setattr(data, 'WORK', work)
    monkeypatch.setattr(data, 'PREP', prep)
    monkeypatch.setattr(data, 'OUT', out)
    joblib.dump(dict(events=pd.DataFrame(events), attempt_accounts={'positive', 'ambiguous'}), work / 'qualification_cache.joblib')
    pd.DataFrame([('001', 'positive'), ('001', 'negative'), ('001', 'ambiguous'), ('002', 'ambiguous')],
                 columns=['bank', 'account']).to_csv(prep / 'bank_account_pairs.csv.gz', index=False)
    rates = pd.Series({'US Dollar': 1.}, name='usd_per_unit')
    rates.to_csv(out / 'train_fx_rates.csv')
    parts = []
    for part in range(2):
        left = data.bucket(transactions['From Account'], 2)
        right = data.bucket(transactions['To Account'], 2)
        transactions.loc[(left == part) | (right == part)].to_csv(prep / f'part_{part:02d}.csv.gz', index=False)
        data.feature_partition(part)
        parts.append(joblib.load(work / f'features_part_{part:02d}.joblib'))
    for name, snapshot in config['snapshots'].items():
        table = pd.concat([part['tables'][name] for part in parts]).sort_values('account_id').set_index('account_id')
        assert table.index.tolist() == ['negative', 'positive']
        assert table.label.tolist() == [0, 1]
        expected = transaction_features(transactions, snapshot, rates).join(
            temporal_behavior_features(transactions, snapshot, rates, account_ids={'negative', 'positive'})).reindex(table.index)
        np.testing.assert_allclose(table[expected.columns], expected, rtol=1e-12, atol=1e-12, equal_nan=True)
        losses = pd.concat([part['losses'] for part in parts])
        assert losses.loc[losses.snapshot.eq(name), 'label'].sum() == 1
