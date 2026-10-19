"""Check streaming and per-account partition equivalence against real Small rows."""
from pathlib import Path
import json

import numpy as np
import pandas as pd
import pytest
import yaml

from src.data.parse_patterns import TRANS_COLUMNS
from src.data.currency import usd_rates
from src.features.transaction import transaction_features
from src.features.temporal_behavior import temporal_behavior_features
from src.models import hi_large_experiment as large
from src.data.parse_patterns import parse_patterns
from src.labels.build_proxy import attempts_without_self_transfers, qualifying_events

RAW = Path('data/raw/HI-Small_Trans.csv')
pytestmark = pytest.mark.skipif(not RAW.exists(), reason='Local Small data unavailable')


def test_chunk_boundaries_and_incomplete_download(tmp_path, monkeypatch):
    monkeypatch.setattr(large, 'WORK', tmp_path)
    raw = RAW.open('rb')
    content = b''.join(raw.readline() for _ in range(42)).rstrip(b'\n')
    raw.close()
    path = tmp_path / 'sample.csv'
    path.write_bytes(content)
    chunks = list(large.transaction_chunks(path, len(content), block_bytes=137))
    actual = pd.concat(chunks, ignore_index=True)
    expected = pd.read_csv(path, names=TRANS_COLUMNS, header=0, dtype=str)
    pd.testing.assert_frame_equal(actual, expected)
    with pytest.raises(ValueError, match='Incomplete raw file'):
        list(large.transaction_chunks(path, len(content) + 1, block_bytes=137))


def test_unsigned_human_notes_are_not_overwritten(tmp_path, monkeypatch):
    monkeypatch.setattr(large, 'OUT', tmp_path)
    directory = tmp_path / 'human_audit'
    directory.mkdir()
    destination = directory / 'human_audit_sample.csv'
    pd.DataFrame([dict(reviewer_agrees_yes_no='', reviewer_corrected_intermediaries='',
                       reviewer_name='', review_date='', notes='Human review in progress')]).to_csv(
                           destination, index=False)
    before = destination.read_bytes()
    with pytest.raises(ValueError, match='contains human review'):
        large.audit([], pd.DataFrame())
    assert destination.read_bytes() == before


def test_partition_preserves_transaction_and_fifo_features():
    frame = pd.read_csv(RAW, nrows=3000, names=TRANS_COLUMNS, header=0, dtype=str)
    frame.Timestamp = pd.to_datetime(frame.Timestamp, format='%Y/%m/%d %H:%M')
    snapshot = dict(observation_start='2022-09-01', observation_end='2022-09-04 23:59:59')
    rates = usd_rates(frame, snapshot['observation_end'])
    frame = frame.loc[frame['Payment Currency'].isin(rates.index)
                      & frame['Receiving Currency'].isin(rates.index)]
    accounts = pd.Series(sorted(set(frame['From Account']) | set(frame['To Account'])))
    selected = set(accounts.loc[large.bucket(accounts, 32) == 0])
    partition = frame.loc[frame['From Account'].isin(selected) | frame['To Account'].isin(selected)]
    full = transaction_features(frame, snapshot, rates).reindex(sorted(selected))
    subset = transaction_features(partition, snapshot, rates).reindex(sorted(selected))
    pd.testing.assert_frame_equal(full, subset)
    full = temporal_behavior_features(frame, snapshot, rates, selected).sort_index()
    subset = temporal_behavior_features(partition, snapshot, rates, selected).sort_index()
    assert not full.empty
    pd.testing.assert_frame_equal(full, subset)
    assert len(selected) > 0 and np.isfinite(rates).all()


@pytest.mark.skipif(not Path('data/processed/HI-Small_train_all_features.csv').exists(),
                    reason='Local Small feature tables unavailable')
def test_real_small_subset_evaluation_pack(tmp_path, monkeypatch):
    monkeypatch.setattr(large, 'WORK', tmp_path / 'work')
    monkeypatch.setattr(large, 'OUT', tmp_path / 'out')
    large.WORK.mkdir()
    large.OUT.mkdir()
    config = yaml.safe_load(Path('configs/hi_large_experiment.yml').read_text())
    config['snapshots'] = yaml.safe_load(Path('configs/data.yml').read_text())['temporal_design']['snapshots']
    config['random_repeats'] = 5
    for split in ['train', 'validation']:
        frame = pd.read_csv(f'data/processed/HI-Small_{split}_all_features.csv', dtype={'account_id': str})
        frame.groupby('label', group_keys=False).head(2000).to_pickle(large.WORK / f'{split}_features.pkl')
    (large.WORK / 'prepared.json').write_text(json.dumps({'source': 'real Small subset, test only'}))
    events = qualifying_events(attempts_without_self_transfers(parse_patterns('data/raw/HI-Small_Patterns.txt')))
    large.evaluate(config, events)
    with np.load(large.OUT / 'validation_scores.npz', allow_pickle=False) as scores:
        np.testing.assert_allclose(scores['seed_mean'], np.mean(
            [scores[f'seed_{s}'] for s in config['seeds']], axis=0))
        expected_ids = pd.read_pickle(large.WORK / 'validation_features.pkl').account_id.tolist()
        assert scores['account_ids'].tolist() == expected_ids
    assert len(pd.read_csv(large.OUT / 'validation_metrics.csv')) == 6
    assert len(pd.read_csv(large.OUT / 'seed_stability.csv')) == 3
    stability = pd.read_csv(large.OUT / 'positive_seed_stability.csv')
    assert stability.certain_top100_seed_count.between(0, 3).all()
    assert (large.OUT / 'sparse_missed_seed_mean.csv').is_file()
