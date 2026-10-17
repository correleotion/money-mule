"""Paired validation bootstrap for the best RF/LightGBM arms. Validation only, no test scoring.

Run from repo root: python -m src.models.tree_uncertainty
Intervals are conditional on the frozen models: they exclude training and selection
uncertainty (45 train positives; arms were picked on this same validation set) and
network/time dependence, so the true uncertainty is wider.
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
from src.models.tree_baselines import make_model, rule_scores


def seed_averaged_scores(config, spec, input_dir):
    feature_set = config["feature_sets"][spec["feature_set"]]
    train = load_inputs(input_dir, "train", feature_set)
    validation = load_inputs(input_dir, "validation", feature_set)
    arm = spec["arm"]
    scores = []
    for seed in config["seeds"]:
        if arm == "smote_2250":
            X, y = resample_training(train["X"], train["y"], "smote",
                                     config["smote_target_positive_count"], seed,
                                     config["smote_k_neighbors"])
            weight = 1
        else:
            X, y, weight = train["X"], train["y"], int(arm.rsplit("_", 1)[1])
        model = make_model(spec["model"], config, seed, weight).fit(X, y)
        scores.append(model.predict_proba(validation["X"])[:, 1])
    return validation["account_ids"], validation["y"], np.mean(scores, axis=0)


def run(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ks = tuple(config["capacity_k_values"])
    base = load_inputs(input_dir, "validation", config["e1_feature_set"])
    y = base["y"]
    score_sets = {"E1_ruleB": rule_scores(base, config["e1_primary"])}
    for name, spec in config["bootstrap"]["selected"].items():
        ids, y_model, scores = seed_averaged_scores(config, spec, input_dir)
        # Account order must match across feature sets or paired draws are meaningless.
        assert (ids == base["account_ids"]).all() and (y_model == y).all()
        score_sets[name] = scores
        print(name, {k: round(v, 4) for k, v in ranking_metrics(y, scores, ks).items()
                     if k in ("pr_auc_ap", "hits_at_100")}, flush=True)
    boot = config["bootstrap"]
    _, intervals, vs_rule = paired_bootstrap(y, score_sets, boot["repeats"], boot["seed"],
                                             ks, reference="E1_ruleB")
    _, _, vs_e2 = paired_bootstrap(y, {k: v for k, v in score_sets.items() if k != "E1_ruleB"},
                                   boot["repeats"], boot["seed"], ks, reference="E2_RF")
    intervals.to_csv(out / "bootstrap_intervals.csv", index=False)
    vs_rule.to_csv(out / "bootstrap_vs_rule.csv", index=False)
    vs_e2.to_csv(out / "bootstrap_vs_E2_RF.csv", index=False)
    pd.DataFrame(score_sets, index=base["account_ids"]).to_csv(out / "seed_averaged_scores.csv")
    (out / "metadata.json").write_text(json.dumps(
        {"config": config["bootstrap"], "test_evaluated": False, "validation_positives": int(y.sum())},
        indent=2), encoding="utf-8")
    return intervals, vs_rule, vs_e2


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/tree_baselines.yml")
    parser.add_argument("--input-dir", default="data/processed")
    parser.add_argument("--output-dir", default="data/processed/tree_uncertainty")
    args = parser.parse_args()
    run(args.config, args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
