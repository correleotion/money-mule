"""E0/E1 baselines and Random Forest / LightGBM on E2/E3. Validation only, no test scoring.

Run from repo root: python -m src.models.tree_baselines
Class weight is the default imbalance handling; SMOTE 2,250 is one comparison arm.
Seed SD is not a confidence interval; validation has only 52 positives.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from lightgbm import LGBMClassifier
from sklearn.ensemble import RandomForestClassifier

from src.evaluation.metrics import ranking_metrics
from src.models.train import load_inputs, resample_training

METRICS = ["pr_auc_ap", "hits_at_25", "hits_at_50", "hits_at_100",
           "precision_at_100", "recall_at_100", "lift_at_100"]


def make_model(name, config, seed, positive_weight):
    weights = {0: 1.0, 1: float(positive_weight)}
    if name == "random_forest":
        return RandomForestClassifier(**config["random_forest"], class_weight=weights,
                                      n_jobs=-1, random_state=seed)
    if name == "lightgbm":
        return LGBMClassifier(**config["lightgbm"], class_weight=weights,
                              n_jobs=-1, random_state=seed, verbose=-1)
    raise ValueError(f"Unknown model: {name}")


def rule_scores(validation, feature):
    """Higher feature value = review first. Standardization is monotone, so ranks are unchanged."""
    return validation["X"][:, validation["feature_names"].tolist().index(feature)]


def run(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ks = tuple(config["capacity_k_values"])
    rows = []

    base = load_inputs(input_dir, "validation", config["e1_feature_set"])
    y = base["y"]
    rng = np.random.default_rng(0)
    random_runs = [ranking_metrics(y, rng.random(len(y)), ks)
                   for _ in range(config["random_baseline_permutations"])]
    rows.append({"experiment": "E0", "model": "random", "arm": "uniform random",
                 "seed": -1, **{m: float(np.mean([r[m] for r in random_runs])) for m in METRICS}})
    for label, feature in [("E1", config["e1_primary"]), ("E1-ref", config["e1_reference"])]:
        result = ranking_metrics(y, rule_scores(base, feature), ks)
        rows.append({"experiment": label, "model": "rule", "arm": feature, "seed": -1,
                     **{m: result[m] for m in METRICS}})

    for experiment, feature_set in config["feature_sets"].items():
        train = load_inputs(input_dir, "train", feature_set)
        validation = load_inputs(input_dir, "validation", feature_set)
        arms = [("class_weight", w) for w in config["class_weights"]] + [("smote_2250", 1)]
        for model_name in config["models"]:
            for arm, weight in arms:
                for seed in config["seeds"]:
                    if arm == "smote_2250":
                        X, yt = resample_training(train["X"], train["y"], "smote",
                                                  config["smote_target_positive_count"],
                                                  seed, config["smote_k_neighbors"])
                    else:
                        X, yt = train["X"], train["y"]
                    model = make_model(model_name, config, seed, weight).fit(X, yt)
                    scores = model.predict_proba(validation["X"])[:, 1]
                    result = ranking_metrics(validation["y"], scores, ks)
                    label = arm if arm == "smote_2250" else f"class_weight_{weight}"
                    rows.append({"experiment": experiment, "model": model_name, "arm": label,
                                 "seed": seed, **{m: result[m] for m in METRICS}})
                    print(experiment, model_name, label, seed,
                          f"AP={result['pr_auc_ap']:.4f} hits@100={result['hits_at_100']:.1f}", flush=True)

    runs = pd.DataFrame(rows)
    runs.to_csv(out / "tree_baseline_runs.csv", index=False)
    summary = (runs.groupby(["experiment", "model", "arm"], sort=False)[METRICS]
               .agg(["mean", "std"]))
    summary.columns = [f"{a}_{b}" for a, b in summary.columns]
    summary = summary.reset_index()
    summary.to_csv(out / "tree_baseline_summary.csv", index=False)
    (out / "metadata.json").write_text(json.dumps({
        "config": config, "test_evaluated": False,
        "validation_rows": int(len(y)), "validation_positives": int(y.sum()),
        "notes": ["E1 rule B chosen before results; rule A is rule-adjacent to the label",
                  "E0 is the mean over random permutations",
                  "Seed SD is not a confidence interval"]}, indent=2), encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/tree_baselines.yml")
    parser.add_argument("--input-dir", default="data/processed")
    parser.add_argument("--output-dir", default="data/processed/tree_baselines")
    args = parser.parse_args()
    run(args.config, args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
