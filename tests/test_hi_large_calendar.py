from copy import deepcopy
from pathlib import Path

import pandas as pd
import pytest
import yaml
from streamlit.testing.v1 import AppTest

from src.models.hi_large_calendar import validate_design, stack_training


def test_calendar_freezes_temporal_boundary():
    config = yaml.safe_load(Path('configs/hi_large_calendar.yml').read_text())
    validate_design(config)
    bad = deepcopy(config)
    bad['snapshots']['validation']['observation_start'] = '2022-09-01 00:00:00'
    with pytest.raises(AssertionError):
        validate_design(bad)
    bad = deepcopy(config)
    bad['reserved_test']['observation_start'] = '2022-10-09 00:00:00'
    with pytest.raises(AssertionError):
        validate_design(bad)


def test_conflicting_labels_across_snapshots_are_rejected():
    tables = {'a': pd.DataFrame({'account_id': ['same'], 'label': [0]}),
              'b': pd.DataFrame({'account_id': ['same'], 'label': [1]})}
    with pytest.raises(ValueError, match='Conflicting'):
        stack_training(tables, ['a', 'b'])


@pytest.mark.skipif(not Path('data/processed/HI-Small_train_transaction_features.csv').exists(), reason='Local Small feature fixture unavailable')
def test_repeated_accounts_allowed_only_across_snapshots():
    table = pd.read_csv('data/processed/HI-Small_train_transaction_features.csv', dtype={'account_id': str})
    tables = {'train': table.head(3), 'train_2': table.head(3)}
    stacked = stack_training(tables, ['train', 'train_2'])
    assert len(stacked) == 6 and stacked.account_id.nunique() == 3
    tables['train'] = pd.concat([table.head(1), table.head(1)])
    with pytest.raises(AssertionError):
        stack_training(tables, ['train'])


@pytest.mark.skipif(not Path('data/processed/hi_large_experiment/metadata.json').exists(), reason='Unpack the Large review ZIP first')
def test_large_dashboard_completed_and_pending_views():
    app = AppTest.from_file(Path('app/large_dashboard.py').resolve()).run(timeout=40)
    assert not app.exception
    assert len(app.tabs) == 5
    assert len(app.dataframe) >= 4
    app.sidebar.radio[0].set_value('Calendar · four training snapshots').run(timeout=40)
    assert not app.exception
