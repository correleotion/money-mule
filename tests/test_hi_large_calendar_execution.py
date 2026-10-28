"""Exercise scoring, diagnostics and checkpoint resume on synthetic snapshots."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

import src.models.hi_large_calendar as calendar


def test_complete_calendar_workflow_and_resume_never_refits(tmp_path, monkeypatch):
    config = yaml.safe_load(Path('configs/hi_large_calendar.yml').read_text())
    config.update(feature_set='test', smote_target=90)
    config['random_repeats'] = 2
    config['random_forest'].update(n_estimators=3, min_samples_leaf=2)
    work, out = tmp_path / 'work', tmp_path / 'out'
    work.mkdir()
    out.mkdir()
    configuration = tmp_path / 'config.yml'
    configuration.write_text(yaml.safe_dump(config))
    monkeypatch.setattr(calendar, 'CONFIG', configuration)
    monkeypatch.setattr(calendar, 'WORK', work)
    monkeypatch.setattr(calendar, 'OUT', out)
    monkeypatch.setattr(calendar, 'REPORT', tmp_path / 'report.md')
    monkeypatch.setitem(calendar.FEATURE_SETS, 'test', ['a', 'b'])
    rng = np.random.default_rng(8)
    hashes, populations = {}, []
    for index, name in enumerate(config['snapshots']):
        table = pd.DataFrame(rng.normal(size=(112, 2)) + index / 10, columns=['a', 'b'])
        table['account_id'] = [f'p{i}' for i in range(12)] + [f'n{i}' for i in range(100)]
        table['label'] = [1] * 12 + [0] * 100
        table['unique_all_counterparties'] = rng.integers(2, 20, len(table))
        table['inbound_txn_count'] = 1
        table['outbound_txn_count'] = 1
        path = work / f'{name}_features.pkl'
        table.to_pickle(path)
        hashes[name] = calendar.digest(path)
        populations.append(dict(snapshot=name, rows=len(table), positives=12))
    pd.DataFrame(populations).to_csv(out / 'population_summary.csv', index=False)
    (out / 'features_complete.json').write_text(json.dumps(dict(
        config_sha256=calendar.digest(configuration), hashes=hashes)))
    calendar.run('all')
    metadata = json.loads((out / 'metadata.json').read_text())
    assert not metadata['test_evaluated'] and not metadata['test_features_built']
    assert not metadata['test_label_counts_inspected']
    assert pd.read_csv(out / 'label_shuffle_metrics.csv').permutation_seed.tolist() == list(range(1001, 1006))
    assert len(pd.read_csv(out / 'bootstrap_draws.csv')) == 1500
    evidence = tmp_path / 'hi_large_calendar_evidence'
    assert len(json.loads((evidence / 'fit_checkpoints.json').read_text())) == 11
    assert (evidence / 'bootstrap_draws.csv').exists()
    assert not list(evidence.glob('*.npz')) and not list(evidence.glob('*.joblib'))
    manifest = json.loads((evidence / 'manifest.json').read_text())
    for name, expected in manifest.items():
        path = evidence / name
        assert b'\r' not in path.read_bytes()
        assert path.stat().st_size == expected['bytes']
        assert calendar.digest(path) == expected['sha256']
    assert all(line == line.rstrip() for line in (tmp_path / 'report.md').read_text().splitlines())
    population = pd.read_csv(out / 'training_population.csv').set_index('arm')
    assert population.loc['four', 'rows'] == 448
    assert population.loc['four', 'unique_positive_accounts'] == 12
    assert population.loc['four', 'repeated_account_rows'] == 336
    original = calendar.digest(out / 'validation_scores.npz')
    def refuse_fit(*args, **kwargs):
        raise AssertionError('Completed score checkpoint must not refit')
    monkeypatch.setattr(calendar, 'make_model', refuse_fit)
    calendar.run('all')
    assert calendar.digest(out / 'validation_scores.npz') == original
    assert not list(work.glob('*test*features*'))
