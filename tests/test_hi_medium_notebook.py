"""Check the notebook's data boundaries and executable experiment workflow."""
import ast
from collections import Counter
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.parse_patterns import TRANS_COLUMNS
from src.labels.snapshot import build_snapshot_labels
from src.evaluation.sparse_ranking import sparse_ranking_metrics, paired_sparse_bootstrap


NOTEBOOK = Path(__file__).resolve().parents[1] / 'notebooks/10_hi_medium_experiment.ipynb'


def notebook_functions():
    namespace = {'pd': pd, 'np': np, 'Counter': Counter, 'TRANS_COLUMNS': TRANS_COLUMNS}
    for cell in json.loads(NOTEBOOK.read_text(encoding='utf-8'))['cells']:
        if cell['cell_type'] == 'code':
            tree = ast.parse(''.join(cell['source']))
            functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
            exec(compile(ast.Module(body=functions, type_ignores=[]), str(NOTEBOOK), 'exec'), namespace)
    return namespace


def raw_row(time, source, dest, bank='001', to_bank='001'):
    return [time, bank, source, to_bank, dest, '100', 'US Dollar', '100', 'US Dollar', 'ACH', '0']


def write_transactions(path, rows):
    frame = pd.DataFrame(rows, columns=TRANS_COLUMNS)
    frame.columns = ['Timestamp', 'From Bank', 'Account', 'To Bank', 'Account', 'Amount Received',
                     'Receiving Currency', 'Amount Paid', 'Payment Currency', 'Payment Format', 'Is Laundering']
    frame.to_csv(path, index=False)


def test_streaming_detects_cross_chunk_ambiguity_and_labels_match_reference(tmp_path):
    functions = notebook_functions()
    rows = [raw_row('2022/09/01 01:00', 'src', 'p'), raw_row('2022/09/01 02:00', 'p', 'dest'),
            raw_row('2022/09/01 03:00', 'src', 'n'), raw_row('2022/09/01 04:00', 'n', 'dest'),
            raw_row('2022/09/02 01:00', 'src', 'amb'), raw_row('2022/09/02 02:00', 'amb', 'dest'),
            raw_row('2022/09/10 01:00', 'amb', 'other', bank='002')]
    path = tmp_path / 'transactions.csv'
    write_transactions(path, rows)
    window = {'observation_start': '2022-09-01', 'observation_end': '2022-09-04 23:59:59',
              'label_start': '2022-09-06', 'label_end': '2022-09-06 23:59:59'}
    counts, ambiguous, daily, total, accounts = functions['stream_profile'](path, {'train': window}, 2)
    assert ambiguous == {'amb'} and total == 7 and daily.transactions.sum() == 7
    assert accounts == 6
    events = pd.DataFrame({'account_id': ['p', 'amb'], 'qualified_at': pd.to_datetime(['2022-09-06 02:00'] * 2)})
    actual = functions['population_labels'](counts['train'], events, {'p', 'amb'}, window, ambiguous)
    transactions = pd.DataFrame(rows, columns=TRANS_COLUMNS)
    expected = build_snapshot_labels(transactions, events, {'p', 'amb'}, window, excluded_accounts=ambiguous)
    pd.testing.assert_frame_equal(actual, expected)
    observed = functions['read_observation'](path, window, 2)
    assert len(observed) == 6 and observed.Timestamp.max() < pd.Timestamp('2022-09-05')
    assert 'Is Laundering' not in observed


def test_complete_notebook_runs_on_synthetic_data_without_test_or_small_files(tmp_path, monkeypatch):
    # Realistic schema and distinct label horizons; every modeled account has external in/out evidence.
    raw = tmp_path / 'data/raw'
    raw.mkdir(parents=True)
    rows, pattern_lines = [], []
    accounts = [f'n{i}' for i in range(130)] + [f'p{i}' for i in range(12)]
    for day in [1, 3]:
        for account in accounts:
            rows += [raw_row(f'2022/09/{day:02d} 01:00', 'src_' + account, account),
                     raw_row(f'2022/09/{day:02d} 02:00', account, 'dest_' + account)]
    for i in range(12):
        day = 6 if i < 6 else 8
        attempt = [raw_row(f'2022/09/{day:02d} 03:00', f'a{i}', f'p{i}'),
                   raw_row(f'2022/09/{day:02d} 04:00', f'p{i}', f'b{i}')]
        for row in attempt:
            row[-1] = '1'
        rows += attempt
        pattern_lines += ['BEGIN LAUNDERING ATTEMPT - STACK'] + [','.join(row) for row in attempt] + ['END LAUNDERING ATTEMPT - STACK']
    for day in [2, 4, 5, 7]:
        rows.append(raw_row(f'2022/09/{day:02d} 01:00', 'self', 'self'))
    write_transactions(raw / 'HI-Medium_Trans.csv', rows)
    (raw / 'HI-Medium_Patterns.txt').write_text('\n'.join(pattern_lines), encoding='utf-8')
    (tmp_path / 'configs').mkdir()
    repo = NOTEBOOK.parents[1]
    (tmp_path / 'configs/data.yml').write_text((repo / 'configs/data.yml').read_text(encoding='utf-8'), encoding='utf-8')
    (tmp_path / 'src').mkdir()  # Notebook root check; imports use installed repository modules.
    monkeypatch.chdir(tmp_path)
    namespace = {'__name__': '__main__'}
    for cell in json.loads(NOTEBOOK.read_text(encoding='utf-8'))['cells']:
        if cell['cell_type'] != 'code':
            continue
        exec(compile(''.join(cell['source']), cell['id'], 'exec'), namespace)
        if cell['id'] == 'hi-medium-01':
            namespace.update({'MODE': 'experiment', 'CHUNK_SIZE': 100, 'SEEDS': [42, 43],
                              'TARGET_POSITIVES': 60, 'BOOTSTRAP_REPEATS': 3,
                              'RF_CONFIG': {'random_forest': {'n_estimators': 3, 'min_samples_leaf': 2, 'max_features': 'sqrt'}}})
    out = namespace['OUT']
    population = pd.read_csv(out / 'population.csv')
    assert population.positives.tolist() == [6, 6]
    assert population.negatives.tolist() == [130, 130]
    assert len(pd.read_csv(out / 'per_seed_metrics.csv')) == 8
    assert len(pd.read_csv(out / 'seed_averaged_metrics.csv')) == 4
    assert len(pd.read_csv(out / 'bootstrap_draws.csv')) == 12
    assert not list(out.glob('*test*'))
    manifest = json.loads((out / 'manifest.json').read_text())
    assert manifest['status'] == 'experiment_complete' and manifest['test_evaluated'] is False
    for split in ['train', 'validation']:
        with np.load(out / f'HI-Medium_{split}_model_inputs.npz') as saved:
            assert saved['X'].shape == (136, 67) and np.isfinite(saved['X']).all()
    # Fitted medians must come from raw train values, before scaling or resampling.
    raw_train = pd.read_csv(out / 'HI-Medium_train_all_features.csv')[namespace['FEATURE_NAMES']]
    np.testing.assert_allclose(namespace['preprocessing'][0].statistics_,
                               raw_train.median().fillna(0).to_numpy())


def test_cross_dataset_table_uses_independent_populations_and_review_capacities(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    small_dir = Path('data/processed/rf_sparse_balance')
    small_dir.mkdir(parents=True)
    small_y = np.array([1] * 10 + [0] * 1990)
    small_scores = np.linspace(0, 1, len(small_y))
    references = []
    for arm in ['class_weight_1', 'class_weight_5', 'smote_2250']:
        references.append({'arm': arm, **sparse_ranking_metrics(small_y, small_scores, np.ones(2000, bool))})
        np.savez(small_dir / f'{arm}_scores.npz', y=small_y, mean_scores=small_scores,
                 window_transaction_counts=np.full(2000, 2))
    pd.DataFrame(references).to_csv(small_dir / 'seed_averaged_metrics.csv', index=False)
    y = np.array([1] * 6 + [0] * 104)
    scores = np.linspace(1, 0, len(y))
    sparse = np.ones(len(y), bool)
    summary = pd.DataFrame([{'dataset': 'HI-Medium', 'arm': 'baseline',
                             **sparse_ranking_metrics(y, scores, sparse, [1, 25, 50, 100])}])
    out = tmp_path / 'out'
    out.mkdir()
    namespace = {'MODE': 'experiment', 'pd': pd, 'np': np, 'Path': Path, 'json': json,
                 'paired_sparse_bootstrap': paired_sparse_bootstrap, 'sparse_ranking_metrics': sparse_ranking_metrics,
                 'validation': {'y': y}, 'averaged': {'baseline': scores, 'class_weight_5': scores}, 'sparse': sparse,
                 'BOOTSTRAP_REPEATS': 3, 'ks': [1, 25, 50, 100], 'OUT': out,
                 'display': lambda value: None, 'summary': summary, 'manifest': {},
                 'file_hash': notebook_functions()['file_hash'], 'VARIANT': 'HI-Medium',
                 'fraction_k': 1, 'SPARSE_MAX_TRANSACTIONS': 3}
    namespace['file_hash'].__globals__.update({'hashlib': __import__('hashlib'), 'Path': Path})
    cell = json.loads(NOTEBOOK.read_text(encoding='utf-8'))['cells'][-1]
    exec(compile(''.join(cell['source']), cell['id'], 'exec'), namespace)
    comparison = pd.read_csv(out / 'cross_dataset_descriptive.csv')
    assert comparison.groupby('dataset').rows.first().to_dict() == {'HI-Medium': 110, 'HI-Small': 2000}
    fractions = pd.read_csv(out / 'review_fraction_0_1_percent.csv')
    assert fractions.groupby('dataset').review_k.first().to_dict() == {'HI-Medium': 1, 'HI-Small': 2}
    # Paired uncertainty is computed only within Medium, never mixing its labels with Small.
    draws = pd.read_csv(out / 'bootstrap_draws.csv')
    assert draws.rows.eq(110).all() and draws.positives.eq(6).all()
