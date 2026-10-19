"""Exercise Large-only routing, observation cutoffs and frozen Medium references."""
import ast
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.evaluation.sparse_ranking import sparse_ranking_metrics
from test_hi_medium_notebook import raw_row, write_transactions

NOTEBOOK = Path(__file__).resolve().parents[1] / 'notebooks/11_hi_large_experiment.ipynb'


def reference_fixture(directory, namespace, status='experiment_complete'):
    directory.mkdir(parents=True)
    metadata = {'variant': 'HI-Medium', 'status': status,
                'snapshots': namespace['SNAPSHOTS'], 'feature_names': namespace['FEATURE_NAMES'],
                'rf': namespace['RF_CONFIG'], 'seeds': namespace['SEEDS'],
                'target_positives': namespace['TARGET_POSITIVES'], 'k_neighbors': namespace['K_NEIGHBORS'],
                'sparse_threshold': namespace['SPARSE_MAX_TRANSACTIONS']}
    (directory / 'manifest.json').write_text(json.dumps(metadata))
    y = np.array([1] * 10 + [0] * 990)
    scores = np.linspace(1, 0, len(y))
    rows = []
    for arm in ['baseline', 'bootstrap_2250', 'smote_2250', 'class_weight_5']:
        np.savez(directory / f'{arm}_scores.npz', y=y, mean_scores=scores, counts=np.full(len(y), 2))
        rows.append({'dataset': 'HI-Medium', 'arm': arm,
                     **sparse_ranking_metrics(y, scores, np.ones(len(y), bool))})
    pd.DataFrame(rows).to_csv(directory / 'seed_averaged_metrics.csv', index=False)


def test_large_complete_workflow_preserves_medium_reference_and_excludes_august(tmp_path, monkeypatch):
    raw = tmp_path / 'data/raw'
    raw.mkdir(parents=True)
    rows = [raw_row('2022/08/01 01:00', 'aug_src', 'aug_only'),
            raw_row('2022/08/01 02:00', 'aug_only', 'aug_dest')]
    accounts = [f'n{i}' for i in range(130)] + [f'p{i}' for i in range(12)]
    for day in [1, 3]:
        for account in accounts:
            rows += [raw_row(f'2022/09/{day:02d} 01:00', 'src_' + account, account),
                     raw_row(f'2022/09/{day:02d} 02:00', account, 'dest_' + account)]
    patterns = []
    for i in range(12):
        day = 6 if i < 6 else 8
        attempt = [raw_row(f'2022/09/{day:02d} 03:00', f'a{i}', f'p{i}'),
                   raw_row(f'2022/09/{day:02d} 04:00', f'p{i}', f'b{i}')]
        for row in attempt:
            row[-1] = '1'
        rows += attempt
        patterns += ['BEGIN LAUNDERING ATTEMPT - STACK'] + [','.join(row) for row in attempt] + ['END LAUNDERING ATTEMPT - STACK']
    for day in [2, 4, 5, 7]:
        rows.append(raw_row(f'2022/09/{day:02d} 01:00', 'self', 'self'))
    write_transactions(raw / 'HI-Large_Trans.csv', rows)
    (raw / 'HI-Large_Patterns.txt').write_text('\n'.join(patterns))
    (tmp_path / 'configs').mkdir()
    (tmp_path / 'configs/data.yml').write_text((NOTEBOOK.parents[1] / 'configs/data.yml').read_text(encoding='utf-8'), encoding='utf-8')
    (tmp_path / 'src').mkdir()
    monkeypatch.chdir(tmp_path)
    namespace = {'__name__': '__main__'}
    reference = tmp_path / 'data/processed/hi_medium_experiment/20261018_complete'
    for cell in json.loads(NOTEBOOK.read_text(encoding='utf-8'))['cells']:
        if cell['cell_type'] != 'code':
            continue
        exec(compile(''.join(cell['source']), cell['id'], 'exec'), namespace)
        if cell['id'] == 'hi-large-01':
            assert namespace['MODE'] == 'profile' and namespace['VARIANT'] == 'HI-Large'
            namespace.update({'MODE': 'experiment', 'CHUNK_SIZE': 100, 'SEEDS': [42, 43],
                'TARGET_POSITIVES': 60, 'BOOTSTRAP_REPEATS': 3,
                'RF_CONFIG': {'random_forest': {'n_estimators': 3, 'min_samples_leaf': 2, 'max_features': 'sqrt'}}})
            reference_fixture(reference, namespace)
            reference_fixture(reference.parent / '20261019_profile', namespace, status='profile_complete')
            original_reference = {p.name: p.read_bytes() for p in reference.iterdir()}
    out = namespace['OUT']
    assert out.parent.name == 'hi_large_experiment'
    manifest = json.loads((out / 'manifest.json').read_text())
    assert manifest['variant'] == 'HI-Large' and manifest['status'] == 'experiment_complete'
    assert not manifest['test_evaluated']
    assert set(manifest['inputs']) == {'HI-Large_Trans.csv', 'HI-Large_Patterns.txt'}
    assert Path(manifest['hi_medium_reference']['directory']).resolve() == reference
    assert len(manifest['hi_medium_reference']['score_hashes']) == 4
    assert original_reference == {p.name: p.read_bytes() for p in reference.iterdir()}
    population = pd.read_csv(out / 'population.csv')
    assert population.positives.tolist() == [6, 6] and population.negatives.tolist() == [130, 130]
    assert len(pd.read_csv(out / 'per_seed_metrics.csv')) == 8
    cross = pd.read_csv(out / 'cross_dataset_descriptive.csv')
    assert cross.groupby('dataset').rows.first().to_dict() == {'HI-Large': 136, 'HI-Medium': 1000}
    assert set(pd.read_csv(out / 'review_fraction_0_1_percent.csv').dataset) == {'HI-Large', 'HI-Medium'}
    assert pd.read_csv(out / 'bootstrap_draws.csv').rows.eq(136).all()
    train = pd.read_csv(out / 'HI-Large_train_all_features.csv')
    assert 'aug_only' not in set(train.account_id)
    np.testing.assert_allclose(namespace['preprocessing'][0].statistics_, train[namespace['FEATURE_NAMES']].median().fillna(0))
    assert not list(out.glob('*test*'))
    with pytest.raises(ValueError, match='different configuration'):
        namespace['find_medium_reference'](reference.parent, reference.parent / '20261019_profile')


def test_missing_reference_and_invalid_selected_reference_are_explicit(tmp_path):
    notebook = json.loads(NOTEBOOK.read_text(encoding='utf-8'))
    tree = ast.parse(''.join(notebook['cells'][-1]['source']))
    helper = next(node for node in tree.body if isinstance(node, ast.FunctionDef))
    namespace = {'Path': Path, 'json': json}
    exec(compile(ast.Module(body=[helper], type_ignores=[]), '<reference>', 'exec'), namespace)
    find = namespace['find_medium_reference']
    assert find(tmp_path / 'missing') is None
    with pytest.raises(ValueError, match='no manifest'):
        find(tmp_path, tmp_path / 'missing')
