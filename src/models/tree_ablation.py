"""E4a/E4b/E5 ablation and tree hyperparameter tuning. Validation only, no test scoring.

Run from repo root: python -m src.models.tree_ablation [--stage ablation|tuning]
E5 removes behavioral columns plus inbound/outbound counts (same rule as src/models/robustness.py).
Intervals are conditional on frozen models and exclude training/selection uncertainty;
with 45 train and 52 validation positives most differences will not be established.
"""
import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.evaluation.metrics import ranking_metrics
from src.evaluation.uncertainty import paired_bootstrap
from src.features.kg import FEATURE_COLUMNS as KG_COLUMNS
from src.features.network import FEATURE_COLUMNS as GRAPH_COLUMNS
from src.models.preprocessing import FEATURE_SETS
from src.models.robustness import variant_columns
from src.models.train import load_inputs, resample_training
from src.models.tree_baselines import METRICS, make_model

SOURCE = "transaction_temporal_behavior_graph_kg"


def column_sets():
    e2 = FEATURE_SETS["transaction"]
    e3 = FEATURE_SETS["transaction_temporal_behavior"]
    sets = {"E2": e2, "E3": e3, "E4a": e3 + GRAPH_COLUMNS, "E4b": e3 + GRAPH_COLUMNS + KG_COLUMNS}
    for name in ["E3", "E4a", "E4b"]:
        sets[f"{name}_E5"] = variant_columns(sets[name], "e5")
    return sets


def seed_scores(config, spec, train, validation, columns, overrides=None):
    names = train["feature_names"].tolist()
    idx = [names.index(c) for c in columns]
    arm, scores = spec["arm"], []
    for seed in config["seeds"]:
        if arm == "smote_2250":
            X, y = resample_training(train["X"][:, idx], train["y"], "smote",
                                     config["smote_target_positive_count"], seed,
                                     config["smote_k_neighbors"])
            weight = 1
        else:
            X, y, weight = train["X"][:, idx], train["y"], int(arm.rsplit("_", 1)[1])
        model = make_model(spec["model"], config, seed, weight)
        if overrides:
            model.set_params(**overrides)
        scores.append(model.fit(X, y).predict_proba(validation["X"][:, idx])[:, 1])
    return np.mean(scores, axis=0)


def run_ablation(config, input_dir, out):
    cfg = config["ablation"]
    ks = tuple(config["capacity_k_values"])
    train = load_inputs(input_dir, "train", SOURCE)
    validation = load_inputs(input_dir, "validation", SOURCE)
    y = validation["y"]
    sets = column_sets()
    rows, scores = [], {}
    for arm_name, spec in cfg["arms"].items():
        for set_name, columns in sets.items():
            s = seed_scores(config, spec, train, validation, columns)
            scores[(arm_name, set_name)] = s
            result = ranking_metrics(y, s, ks)
            rows.append({"arm": arm_name, "feature_set": set_name, "inputs": len(columns),
                         **{m: result[m] for m in METRICS}})
            print(arm_name, set_name, len(columns), f"AP={result['pr_auc_ap']:.4f}",
                  f"hits@100={result['hits_at_100']:.1f}", flush=True)
    pd.DataFrame(rows).to_csv(out / "ablation_metrics.csv", index=False)
    diffs = []
    for arm_name in cfg["arms"]:
        for candidate, reference in cfg["pairs"]:
            _, _, d = paired_bootstrap(
                y, {candidate: scores[(arm_name, candidate)], reference: scores[(arm_name, reference)]},
                cfg["bootstrap_repeats"], 42, ks, reference=reference)
            d = d[d.metric.isin(["pr_auc_ap", "hits_at_100"])].assign(arm=arm_name)
            diffs.append(d)
    pd.concat(diffs).to_csv(out / "ablation_paired_differences.csv", index=False)


def run_tuning(config, input_dir, out):
    cfg = config["tuning"]
    ks = tuple(config["capacity_k_values"])
    columns = column_sets()[cfg["feature_set"]]
    train = load_inputs(input_dir, "train", SOURCE)
    validation = load_inputs(input_dir, "validation", SOURCE)
    y = validation["y"]
    arms = {"random_forest": {"model": "random_forest", "arm": "smote_2250"},
            "lightgbm": {"model": "lightgbm", "arm": "class_weight_50"}}
    rows, scores = [], {}
    for model_name, spec in arms.items():
        grid = cfg[model_name]
        for values in itertools.product(*grid.values()):
            params = dict(zip(grid.keys(), values))
            s = seed_scores(config, spec, train, validation, columns, params)
            scores[(model_name, json.dumps(params))] = s
            result = ranking_metrics(y, s, ks)
            rows.append({"model": model_name, "params": json.dumps(params),
                         **{m: result[m] for m in METRICS}})
            print(model_name, params, f"AP={result['pr_auc_ap']:.4f}",
                  f"hits@100={result['hits_at_100']:.1f}", flush=True)
    table = pd.DataFrame(rows)
    table.to_csv(out / "tuning_metrics.csv", index=False)
    default = {"random_forest": json.dumps({"min_samples_leaf": 5, "max_features": "sqrt"}),
               "lightgbm": json.dumps({"num_leaves": 15, "min_child_samples": 20, "n_estimators": 200})}
    diffs = []
    for model_name in arms:
        sub = table[table.model == model_name]
        best = sub.sort_values("pr_auc_ap", ascending=False).iloc[0].params
        if best == default[model_name]:
            continue
        _, _, d = paired_bootstrap(
            y, {"tuned": scores[(model_name, best)], "default": scores[(model_name, default[model_name])]},
            config["ablation"]["bootstrap_repeats"], 42, ks, reference="default")
        diffs.append(d[d.metric.isin(["pr_auc_ap", "hits_at_100"])].assign(model=model_name, best=best))
    pd.concat(diffs).to_csv(out / "tuning_vs_default.csv", index=False) if diffs else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=["ablation", "tuning"], required=True)
    parser.add_argument("--config", default="configs/tree_baselines.yml")
    parser.add_argument("--input-dir", default="data/processed")
    parser.add_argument("--output-dir", default="data/processed/tree_ablation")
    args = parser.parse_args()
    config = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    (run_ablation if args.stage == "ablation" else run_tuning)(config, args.input_dir, out)


if __name__ == "__main__":
    main()
