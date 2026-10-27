"""Plan B must retain the reference and stop before test on incomplete gates."""
import numpy as np
import pandas as pd
import pytest
import yaml
from pathlib import Path

from src.models.hi_large_september import require_gate, check_scores, start_test
import src.models.hi_large_september as september


def audit_fixture(tmp_path, monkeypatch, source, rows):
    import json
    import zipfile
    owners = [(row[i], row[j]) for row in rows for i, j in [(1, 2), (3, 4)] if row[j]]
    pd.DataFrame(owners, columns=['Bank ID', 'Account Number']).drop_duplicates().to_csv(
        source.parent / 'HI-Large_accounts.csv', index=False)
    pack_path = tmp_path / 'audit.zip'
    with zipfile.ZipFile(pack_path, 'w') as pack:
        pack.writestr('metadata.json', json.dumps({'raw': {'raw_sha256': september.digest(source),
            'rows': len(rows), 'missing': {'Timestamp': 0}}}))
        pack.writestr('excluded_ambiguous_accounts.csv', 'account,bank\n')
        pack.writestr('daily_activity.csv', 'date,transaction_rows\n2022-09-03,1\n')
    monkeypatch.setattr(september, 'AUDIT_PACK', pack_path)


def test_positive_loss_or_missing_split_prevents_test():
    summary = pd.DataFrame({'snapshot': ['train', 'validation', 'test'],
                            'excluded_eligible_positives': [0, 0, 0]})
    require_gate(summary)
    summary.loc[2, 'excluded_eligible_positives'] = 1
    with pytest.raises(ValueError, match='proxy positives'):
        require_gate(summary)
    with pytest.raises(ValueError, match='all September splits'):
        require_gate(summary.iloc[:2])


def test_changed_validation_scores_reject_reconstructed_model():
    check_scores(np.array([.1, .8]), np.array([.1, .8]))
    with pytest.raises(AssertionError):
        check_scores(np.array([.8, .1]), np.array([.1, .8]))


def test_one_shot_marker_refuses_second_scoring_attempt(tmp_path):
    marker = tmp_path / 'test_started.txt'
    start_test(marker)
    with pytest.raises(FileExistsError):
        start_test(marker)


def test_frozen_september_test_retains_one_day_embargo():
    config = yaml.safe_load(Path('configs/hi_large_september.yml').read_text())
    snapshot = config['snapshots']['test']
    assert snapshot['observation_start'] == '2022-09-05 00:00:00'
    assert pd.Timestamp(snapshot['label_start']) - pd.Timestamp(snapshot['observation_end']) == pd.Timedelta(days=1, seconds=1)
    assert config['sparse_max_external_transactions'] == 3
    assert config['seeds'] == [42, 43, 44]


def test_streamed_preparation_keeps_cutoff_rows_and_full_source_identities(tmp_path, monkeypatch):
    from test_hi_medium_notebook import raw_row, write_transactions
    raw = tmp_path / 'data/raw'
    raw.mkdir(parents=True)
    source = raw / 'HI-Large_Trans.csv'
    rows = [raw_row('2022/09/03 01:00', '001', '002'),
            raw_row('2022/09/08 02:00', '002', '003'),
            raw_row('2022/09/10 03:00', 'outside', 'other')]
    write_transactions(source, rows)
    audit_fixture(tmp_path, monkeypatch, source, rows)
    config = yaml.safe_load(Path('configs/hi_large_september.yml').read_text())
    config.update(transaction_bytes=source.stat().st_size, partitions=2)
    manifest = {'raw_rows': 3, 'inputs': {source.name: {'sha256': september.digest(source)}}}
    work, out = tmp_path / 'work', tmp_path / 'out'
    out.mkdir()
    monkeypatch.setattr(september, 'PREP', work)
    monkeypatch.setattr(september, 'OUT', out)
    monkeypatch.chdir(tmp_path)
    september.prepare(config, tmp_path, manifest)
    observed = pd.concat([september.partition(p) for p in work.glob('part_*.csv.gz')])
    assert set(observed['From Account']) == {'001', '002'}
    assert observed.Timestamp.max() == pd.Timestamp('2022-09-08 02:00')
    pairs = pd.read_csv(work / 'bank_account_pairs.csv.gz', dtype=str)
    assert {'outside', 'other', '001', '002', '003'} == set(pairs.account)
    # Complete preparation is reusable without appending duplicate observations.
    before = {p.name: september.digest(p) for p in work.glob('part_*.csv.gz')}
    september.prepare(config, tmp_path, manifest)
    assert before == {p.name: september.digest(p) for p in work.glob('part_*.csv.gz')}


@pytest.mark.parametrize('column,value', [(0, '2022/09/03 25:00'), (7, '-1'), (2, '')])
def test_streamed_preparation_rejects_corrupt_source(tmp_path, monkeypatch, column, value):
    from test_hi_medium_notebook import raw_row, write_transactions
    raw = tmp_path / 'data/raw'
    raw.mkdir(parents=True)
    source = raw / 'HI-Large_Trans.csv'
    row = raw_row('2022/09/03 01:00', '001', '002')
    row[column] = value
    write_transactions(source, [row])
    audit_fixture(tmp_path, monkeypatch, source, [row])
    config = yaml.safe_load(Path('configs/hi_large_september.yml').read_text())
    config.update(transaction_bytes=source.stat().st_size, partitions=2)
    manifest = {'raw_rows': 1, 'inputs': {source.name: {'sha256': september.digest(source)}}}
    work, out = tmp_path / 'work', tmp_path / 'out'
    out.mkdir()
    monkeypatch.setattr(september, 'PREP', work)
    monkeypatch.setattr(september, 'OUT', out)
    monkeypatch.chdir(tmp_path)
    import pyarrow as pa
    with pytest.raises((AssertionError, pa.ArrowInvalid)):
        september.prepare(config, tmp_path, manifest)
    assert not (work / 'prepared.json').exists()
