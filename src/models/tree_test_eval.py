"""One-shot test evaluation of the arms frozen in configs/tree_baselines.yml.

Run from repo root: python -m src.models.tree_test_eval
Models are refit on train only (same seeds as validation); nothing is re-selected from test.
Re-running after changing the config or training data makes the test set a selection set.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.evaluation.metrics import ranking_metrics
from src.evaluation.uncertainty import paired_bootstrap
from src.models.train import load_inputs, resample_training
from src.models.tree_baselines import METRICS, make_model, rule_scores


def test_scores(config, spec, input_dir):
    feature_set = config["feature_sets"][spec["feature_set"]]
    train = load_inputs(input_dir, "train", feature_set)
    test = load_inputs(input_dir, "test", feature_set)
    arm, scores = spec["arm"], []
    for seed in config["seeds"]:
        if arm == "smote_2250":
            X, y = resample_training(train["X"], train["y"], "smote",
                                     config["smote_target_positive_count"], seed,
                                     config["smote_k_neighbors"])
            weight = 1
        else:
            X, y, weight = train["X"], train["y"], int(arm.rsplit("_", 1)[1])
        scores.append(make_model(spec["model"], config, seed, weight)
                      .fit(X, y).predict_proba(test["X"])[:, 1])
    return test["account_ids"], test["y"], np.mean(scores, axis=0)


def run(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ks = tuple(config["capacity_k_values"])
    base = load_inputs(input_dir, "test", config["e1_feature_set"])
    y = base["y"]
    score_sets = {"E1_ruleB": rule_scores(base, config["e1_primary"])}
    for name, spec in config["bootstrap"]["selected"].items():
        ids, y_model, scores = test_scores(config, spec, input_dir)
        assert (ids == base["account_ids"]).all() and (y_model == y).all()
        score_sets[name] = scores
    rng = np.random.default_rng(0)
    random_runs = [ranking_metrics(y, rng.random(len(y)), ks)
                   for _ in range(config["random_baseline_permutations"])]
    rows = [{"variant": "E0_random", **{m: float(np.mean([r[m] for r in random_runs])) for m in METRICS}},
            {"variant": "E1_ruleA_reference",
             **{m: ranking_metrics(y, rule_scores(base, config["e1_reference"]), ks)[m] for m in METRICS}}]
    rows += [{"variant": n, **{m: ranking_metrics(y, s, ks)[m] for m in METRICS}}
             for n, s in score_sets.items()]
    pd.DataFrame(rows).to_csv(out / "test_metrics.csv", index=False)
    boot = config["bootstrap"]
    _, intervals, vs_rule = paired_bootstrap(y, score_sets, boot["repeats"], boot["seed"],
                                             ks, reference="E1_ruleB")
    _, _, vs_e2 = paired_bootstrap(y, {k: v for k, v in score_sets.items() if k != "E1_ruleB"},
                                   boot["repeats"], boot["seed"], ks, reference="E2_RF")
    intervals.to_csv(out / "test_bootstrap_intervals.csv", index=False)
    vs_rule.to_csv(out / "test_bootstrap_vs_rule.csv", index=False)
    vs_e2.to_csv(out / "test_bootstrap_vs_E2_RF.csv", index=False)
    (out / "metadata.json").write_text(json.dumps(
        {"test_rows": int(len(y)), "test_positives": int(y.sum()), "selected": boot["selected"],
         "note": "single evaluation of arms frozen on validation"}, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/tree_baselines.yml")
    parser.add_argument("--input-dir", default="data/processed")
    parser.add_argument("--output-dir", default="data/processed/tree_test_eval")
    args = parser.parse_args()
    run(args.config, args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
