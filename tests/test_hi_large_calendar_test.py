"""Holdout inference preserves trained preprocessing and observation cutoffs."""
import joblib
import json
import numpy as np
import pandas as pd
import pytest
import yaml
from sklearn.ensemble import RandomForestClassifier

import src.models.hi_large_calendar_test as holdout
import src.models.hi_large_calendar_data as data
from src.data.parse_patterns import TRANS_COLUMNS
from src.models.calendar_training import fit_column_statistics, transform_blocks


def test_coverage_exception_requires_exact_recorded_authorization(tmp_path, monkeypatch):
    monkeypatch.setattr(holdout, 'OUT', tmp_path)
    with pytest.raises(ValueError, match='explicit recorded'):
        holdout.coverage_decision()
    (tmp_path/'frozen_protocol.json').write_text('{}')
    summary = dict(rows=3, positives=1, excluded_eligible_positives=1)
    decision = dict(protocol_sha256=holdout.digest(tmp_path/'frozen_protocol.json'),
        runner_after_sha256=holdout.digest(holdout.__file__), proceed_on_retained_cohort=True,
        population=summary, excluded_positive_ids=['A'])
    (tmp_path/'coverage_decision.json').write_text(json.dumps(decision))
    pd.DataFrame(dict(account_id=['A'],label=[1])).to_csv(tmp_path/'excluded_snapshot_eligible_accounts.csv', index=False)
    assert holdout.coverage_decision(summary)['proceed_on_retained_cohort']
    with pytest.raises(ValueError, match='population changed'):
        holdout.coverage_decision(dict(summary, positives=2))
    pd.DataFrame(dict(account_id=['B'],label=[1])).to_csv(tmp_path/'excluded_snapshot_eligible_accounts.csv', index=False)
    with pytest.raises(ValueError, match='identities changed'):
        holdout.coverage_decision(summary)


def test_block_inference_matches_saved_model_and_never_fits(monkeypatch):
    rng = np.random.default_rng(42)
    X = rng.normal(size=(151, 3))
    y = (X[:, 0] > 0).astype(int)
    model = RandomForestClassifier(n_estimators=7, random_state=42).fit(X, y)
    expected = model.predict_proba(X)[:, 1]
    def refuse_fit(*args, **kwargs):
        raise AssertionError('Holdout must not fit')
    monkeypatch.setattr(model, 'fit', refuse_fit)
    actual = holdout.predict_blocks(model, X, block_rows=13)
    assert holdout.compare_validation(actual, expected) == 0
    with pytest.raises(AssertionError):
        holdout.compare_validation(actual + 1e-5, expected)
    invalid = X.copy()
    invalid[-1, 0] = np.nan
    with pytest.raises(ValueError, match='Nonfinite'):
        holdout.predict_blocks(model, invalid)


def test_holdout_transformation_uses_saved_training_statistics():
    train = np.array([[1., 10.], [3., 20.], [5., 30.]])
    stats = fit_column_statistics(train)
    original = {key: value.copy() for key, value in stats.items()}
    test = np.array([[np.nan, 1000.], [99., 2000.]])
    output = np.empty_like(test)
    transform_blocks(test, output, stats, block_rows=1)
    np.testing.assert_allclose(output[0], (np.array([3., 1000.])-stats['means'])/stats['scales'])
    for key in stats:
        np.testing.assert_array_equal(stats[key], original[key])


def test_holdout_partition_uses_reserved_window_and_excludes_ambiguous(tmp_path, monkeypatch):
    out, work = tmp_path/'out', tmp_path/'work'
    prep = work/'prepared'
    out.mkdir()
    prep.mkdir(parents=True)
    snapshot = dict(observation_start='2022-10-30 00:00:00', observation_end='2022-11-02 23:59:59',
                    label_start='2022-11-04 00:00:00', label_end='2022-11-04 23:59:59')
    config = dict(partitions=2, snapshots={'test': snapshot})
    (out/'extraction_config.yml').write_text(yaml.safe_dump(config))
    monkeypatch.setattr(holdout, 'OUT', out)
    monkeypatch.setattr(holdout, 'WORK', work)
    for name in ['CONFIG', 'OUT', 'WORK', 'PREP']:
        monkeypatch.setattr(data, name, getattr(data, name))
    rows = []
    for account in ['positive', 'negative', 'ambiguous']:
        rows += [[pd.Timestamp('2022-10-30 01:00'), '001', 'source', '001', account,
                  100., 'US Dollar', 100., 'US Dollar', 'ACH'],
                 [pd.Timestamp('2022-10-30 02:00'), '001', account, '001', 'sink',
                  50., 'US Dollar', 50., 'US Dollar', 'ACH']]
    # Neither an embargo-day nor label-day transfer can enter the features.
    for day in ['2022-11-03', '2022-11-04']:
        rows += [[pd.Timestamp(day), '001', 'future', '001', 'positive',
                  1e12, 'US Dollar', 1e12, 'US Dollar', 'ACH']]
    frame = pd.DataFrame(rows, columns=TRANS_COLUMNS[:-1])
    events = pd.DataFrame(dict(account_id=['positive', 'ambiguous'], qualified_at=pd.to_datetime(['2022-11-04']*2)))
    joblib.dump(dict(events=events, attempt_accounts={'positive', 'ambiguous'}), work/'qualification_cache.joblib')
    pd.DataFrame([['001','positive'], ['001','negative'], ['001','ambiguous'], ['002','ambiguous']],
        columns=['bank','account']).to_csv(prep/'bank_account_pairs.csv.gz', index=False)
    pd.Series({'US Dollar':1.}, name='usd_per_unit').to_csv(out/'train_fx_rates.csv')
    tables, losses = [], []
    for part in range(2):
        left = data.bucket(frame['From Account'], 2)
        right = data.bucket(frame['To Account'], 2)
        frame.loc[(left == part) | (right == part)].to_csv(prep/f'part_{part:02d}.csv.gz', index=False)
        holdout.feature_worker(part)
        saved = joblib.load(work/f'features_part_{part:02d}.joblib')
        tables.append(saved['tables']['test'])
        losses.append(saved['losses'])
    result = pd.concat(tables).sort_values('account_id').set_index('account_id')
    assert result.index.tolist() == ['negative', 'positive']
    assert result.label.tolist() == [0, 1]
    assert result.loc['positive', 'inbound_total'] == 100
    assert result.loc['positive', 'outbound_total'] == 50
    assert pd.concat(losses).label.sum() == 1
