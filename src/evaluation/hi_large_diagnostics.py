"""Conditional bootstrap and train-label shuffle for the frozen Large validation run."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import yaml

from src.evaluation.metrics import ranking_metrics
from src.evaluation.uncertainty import paired_bootstrap
from src.models.hi_large_experiment import OUT, WORK
from src.models.preprocessing import FEATURE_SETS
from src.models.train import resample_training
from src.models.tree_baselines import make_model


def run():
    config = yaml.safe_load(Path('configs/hi_large_experiment.yml').read_text())
    frozen = json.loads((OUT / 'metadata.json').read_text())
    settings = yaml.safe_load(Path('configs/tree_baselines.yml').read_text())
    assert frozen['config'] == config and frozen['model'] == settings['random_forest']
    with np.load(OUT / 'validation_scores.npz', allow_pickle=False) as saved:
        y, ids = saved['y'], saved['account_ids']
        score_sets = {'E1_ruleB': saved['rule_B'], 'E3_RF_seed_mean': saved['seed_mean']}
        actual_seed42 = saved['seed_42']
    draws, intervals, differences = paired_bootstrap(
        y, score_sets, repeats=500, seed=42, reference='E1_ruleB')
    draws.to_csv(OUT / 'bootstrap_draws.csv', index=False)
    intervals.to_csv(OUT / 'bootstrap_intervals.csv', index=False)
    differences.to_csv(OUT / 'bootstrap_vs_ruleB.csv', index=False)
    print('Bootstrap: 500 paired class-stratified draws complete', flush=True)

    train = pd.read_pickle(WORK / 'train_features.pkl')
    validation = pd.read_pickle(WORK / 'validation_features.pkl')
    assert validation.account_id.tolist() == ids.tolist()
    np.testing.assert_array_equal(validation.label, y)
    columns = FEATURE_SETS[config['feature_set']]
    pipeline = make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True), StandardScaler())
    X = pipeline.fit_transform(train[columns])
    V = pipeline.transform(validation[columns])
    assert np.isfinite(X).all() and np.isfinite(V).all()
    rows = [dict(labels='actual', repeat=0, permutation_seed=-1, model_seed=42,
                 **ranking_metrics(y, actual_seed42))]
    shuffled_scores = {}
    # Same diagnostic as Small: vary five label permutations, keep model/SMOTE seed 42.
    for repeat in range(1, 6):
        seed = 1000 + repeat
        shuffled = np.random.default_rng(seed).permutation(train.label.to_numpy())
        assert shuffled.sum() == train.label.sum()
        sampled_X, sampled_y = resample_training(X, shuffled, 'smote', config['smote_target'], 42)
        scores = make_model('random_forest', settings, 42, 1).fit(
            sampled_X, sampled_y).predict_proba(V)[:, 1]
        result = dict(labels='shuffled', repeat=repeat, permutation_seed=seed, model_seed=42,
                      **ranking_metrics(y, scores))
        rows.append(result)
        shuffled_scores[f'shuffle_{repeat}'] = scores
        pd.DataFrame(rows).to_csv(OUT / 'label_shuffle_metrics.csv', index=False)
        np.savez_compressed(OUT / 'label_shuffle_scores.npz', account_ids=ids, y=y, **shuffled_scores)
        print(result, flush=True)
        del sampled_X, sampled_y
    (OUT / 'diagnostics_metadata.json').write_text(json.dumps(dict(
        config=config, bootstrap_repeats=500, bootstrap_seed=42,
        reference='E1_ruleB', candidate='E3_RF_seed_mean',
        shuffle_permutation_seeds=list(range(1001, 1006)), shuffle_model_seed=42,
        test_evaluated=False,
        limitations=['Intervals condition on fixed models and class counts; exclude training/selection uncertainty, '
                     'prevalence uncertainty and time/network dependence.',
                     'Five label shuffles are a diagnostic, not proof of no leakage or a formal significance test.',
                     'Shuffle comparison uses actual seed 42, not the three-seed ensemble.']), indent=2))


if __name__ == '__main__':
    run()
