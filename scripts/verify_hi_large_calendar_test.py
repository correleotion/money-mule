"""Read back the completed Calendar holdout and verify saved evidence, without fit."""
import json
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd

from src.evaluation.sparse_ranking import sparse_ranking_metrics
from src.models.hi_large_calendar_data import digest, write_json
from src.models.preprocessing import FEATURE_SETS
from src.models.hi_large_calendar_test import coverage_decision


def main():
    out = Path('data/processed/hi_large_calendar_test')
    work = Path('data/interim/hi_large_calendar_test')
    evidence = Path('reports/hi_large_calendar_test_evidence')
    frozen = json.loads((out / 'frozen_protocol.json').read_text())
    checks = []
    def check(name, condition):
        if not condition:
            raise AssertionError(name)
        checks.append(name)
    for name, expected in frozen['hashes'].items():
        if name.endswith('hi_large_calendar_test.py'):
            decision = coverage_decision()
            check('authorized runner amendment', expected == decision['runner_before_sha256'] and digest(name) == decision['runner_after_sha256'])
            check('original runner retained', digest(out/'runner_before_coverage_decision.py') == expected)
        else:
            check(f'unchanged frozen input: {name}', digest(name) == expected)
    prepared = json.loads((work/'prepared/prepared.json').read_text())
    reference = json.loads(Path('data/processed/hi_large_experiment/20261019_031756_011235/manifest.json').read_text())
    check('verified raw source', prepared['raw_sha256'] == reference['inputs']['HI-Large_Trans.csv']['sha256'])
    check('only reserved test extraction', prepared['preparation_config']['snapshots'] == {'test': frozen['config']['reserved_test']})
    table = pd.read_pickle(work / 'test_features.pkl')
    complete = json.loads((out/'features_complete.json').read_text())
    check('feature checksum', digest(work/'test_features.pkl') == complete['feature_sha256'])
    check('unique nonmissing identities', table.account_id.notna().all() and table.account_id.is_unique)
    check('binary labels', set(table.label) == {0, 1})
    columns = FEATURE_SETS[frozen['config']['feature_set']]
    check('67 model features', len(columns) == 67)
    check('no infinite features', not np.isinf(table[columns].to_numpy(float)).any())
    summary = pd.read_csv(out/'population_summary.csv').iloc[0]
    check('population counts', len(table) == summary.rows and table.label.sum() == summary.positives)
    decision = coverage_decision(summary)
    check('coverage amendment document preserved', digest('docs/hi_large_calendar_test_coverage_decision.md') == decision['amendment_sha256'])
    check('disclosed positive exclusion matches authorization', summary.excluded_eligible_positives == 1)
    removed = pd.read_csv(out/'excluded_snapshot_eligible_accounts.csv')
    check('exclusion counts', len(removed) == summary.excluded_eligible_rows and removed.label.sum() == 1)
    with np.load(out/'test_scores.npz', allow_pickle=False) as saved:
        scores = {key: saved[key] for key in saved.files}
    np.testing.assert_array_equal(scores['account_ids'], table.account_id.to_numpy(str))
    np.testing.assert_array_equal(scores['y'], table.label.to_numpy())
    checks.append('score identities and labels match features')
    counts = (table.inbound_txn_count + table.outbound_txn_count).to_numpy()
    np.testing.assert_array_equal(scores['counts'], counts)
    sparse = counts <= frozen['config']['sparse_max_external_transactions']
    check('sparse count', int(((scores['y'] == 1) & sparse).sum()) == summary.sparse_positives)
    metrics = pd.read_csv(out/'test_metrics.csv')
    for arm in ['single', 'four']:
        for seed in frozen['config']['seeds']:
            key = f'{arm}_{seed}'
            path = out/'seed_scores'/f'{key}.npz'
            checkpoint = json.loads((out/'seed_scores'/f'{key}.json').read_text())
            check(f'{key} coverage authorization', checkpoint['signature']['coverage_decision_sha256'] == digest(out/'coverage_decision.json'))
            check(f'{key} prediction checksum', digest(path) == checkpoint['sha256'])
            check(f'{key} never refitted', checkpoint['model_refitted'] is False)
            with np.load(path, allow_pickle=False) as saved:
                np.testing.assert_array_equal(scores[key], saved['score'])
                np.testing.assert_array_equal(scores['account_ids'], saved['account_ids'])
            row = metrics.loc[metrics.model.eq(arm) & metrics.seed.eq(seed)].iloc[0]
            actual = sparse_ranking_metrics(scores['y'], scores[key], sparse)
            for metric, value in actual.items():
                if metric == 'pr_auc_ap' or '_at_' in metric:
                    np.testing.assert_allclose(row[metric], value, rtol=1e-12, atol=1e-12)
            checks.append(f'{key} metrics reproduced')
        expected = np.mean([scores[f'{arm}_{seed}'] for seed in frozen['config']['seeds']], axis=0)
        np.testing.assert_array_equal(expected, scores[f'{arm}_mean'])
        checks.append(f'{arm} ensemble average exact')
    for key in ['single_mean', 'four_mean', 'rule_B']:
        row = metrics.loc[metrics.model.eq(key)].iloc[0]
        actual = sparse_ranking_metrics(scores['y'], scores[key], sparse)
        for metric, value in actual.items():
            if metric == 'pr_auc_ap' or '_at_' in metric:
                np.testing.assert_allclose(row[metric], value, rtol=1e-12, atol=1e-12)
        checks.append(f'{key} metrics reproduced')
    scored = json.loads((out/'test_scored.json').read_text())
    check('failed coverage gate disclosed', scored['zero_positive_loss_gate_met'] is False)
    check('scoring tied to coverage authorization', scored['coverage_decision_sha256'] == digest(out/'coverage_decision.json'))
    check('combined score checksum', scored['scores_sha256'] == digest(out/'test_scores.npz'))
    draws = pd.read_csv(out/'bootstrap_draws.csv')
    check('500 paired draws per arm', draws.groupby('variant')['repeat'].nunique().to_dict() ==
          {key:500 for key in ['single_mean','four_mean','rule_B']})
    for row in pd.read_csv(out/'bootstrap_intervals.csv').itertuples():
        values = draws.loc[draws.variant.eq(row.variant), row.metric]
        np.testing.assert_allclose([row.lower_95,row.upper_95], values.quantile([.025,.975]), rtol=1e-10, atol=1e-12)
    for filename in ['bootstrap_comparison.csv', 'bootstrap_vs_ruleB.csv']:
        for row in pd.read_csv(out/filename).itertuples():
            pivoted = draws.pivot(index='repeat', columns='variant', values=row.metric)
            delta = pivoted[row.variant]-pivoted[row.reference]
            np.testing.assert_allclose([row.lower_95,row.upper_95], delta.quantile([.025,.975]), rtol=1e-10, atol=1e-12)
            point = metrics.set_index('model')
            np.testing.assert_allclose(row.estimate, point.loc[row.variant,row.metric]-point.loc[row.reference,row.metric], rtol=1e-10, atol=1e-12)
    checks.append('all bootstrap interval/difference quantiles reproduced')
    existing = json.loads((evidence/'manifest.json').read_text())
    for name, expected in existing.items():
        check(f'evidence checksum: {name}', digest(evidence/name) == expected['sha256'])
    result = dict(checks_passed=len(checks), rows=len(table), positives=int(table.label.sum()),
        zero_positive_loss_gate_met=False, excluded_eligible_positives=1,
        sparse_positives=int(summary.sparse_positives), feature_missing=table[columns].isna().sum().loc[lambda s:s>0].to_dict(),
        checks=checks, scope='Read-back verification only; no fit or new model selection. Bootstrap quantiles verified from saved draws.')
    write_json(out/'verification.json', result)
    for name, source in [('verification.json',out/'verification.json'), ('prepared.json',work/'prepared/prepared.json'),
                         ('stage_timings.csv',out/'stage_timings.csv')]:
        shutil.copyfile(source, evidence/name)
    manifest = {p.name:dict(bytes=p.stat().st_size,sha256=digest(p)) for p in evidence.iterdir() if p.name != 'manifest.json'}
    write_json(evidence/'manifest.json', manifest)
    print(json.dumps({key:result[key] for key in ['checks_passed','rows','positives','sparse_positives']}, indent=2))


if __name__ == '__main__':
    main()
