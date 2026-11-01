"""Validation-only RF test of the SMOTE multiplier (experiment branch).

Run: python -m src.models.rf_smote_level (writes data/processed/rf_smote_level).
Uses the saved train-fitted E3 inputs; the test split is never loaded.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.evaluation.sparse_ranking import sparse_ranking_metrics, paired_sparse_bootstrap
from src.models.rf_sparse_balance import raw_window_counts, assess_candidate, _hash
from src.models.train import load_inputs, resample_training
from src.models.tree_baselines import make_model


def run(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    targets = config["smote_targets"]
    if targets[0] != 2250:
        raise ValueError("The 2,250 reference arm must come first")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    train = load_inputs(input_dir, "train", config["feature_set"])
    val = load_inputs(input_dir, "validation", config["feature_set"])
    counts = raw_window_counts(input_dir, "validation", val)
    y = val["y"]
    sparse = counts <= config["sparse_max_transactions"]
    rows, averages = [], {}
    for target in targets:
        arm = f"smote_{target}"
        per_seed = []
        for seed in config["seeds"]:
            X, ty = resample_training(train["X"], train["y"], "smote", target, seed, config["smote_k_neighbors"])
            scores = make_model("random_forest", config, seed, 1).fit(X, ty).predict_proba(val["X"])[:, 1]
            per_seed.append(scores)
            row = {"arm": arm, "seed": seed, "target": target, **sparse_ranking_metrics(y, scores, sparse, config["capacity_k_values"])}
            rows.append(row)
            print(f"{arm} seed={seed}: AP={row['pr_auc_ap']:.6f} hits100={row['hits_at_100']:g} "
                  f"sparseFP100={row['sparse_false_positives_at_100']:g}", flush=True)
        averages[arm] = np.mean(per_seed, axis=0)
    pd.DataFrame(rows).to_csv(out / "per_seed_metrics.csv", index=False)
    metrics = {a: sparse_ranking_metrics(y, s, sparse, config["capacity_k_values"]) for a, s in averages.items()}
    pd.DataFrame([{"arm": a, **m} for a, m in metrics.items()]).to_csv(out / "seed_averaged_metrics.csv", index=False)
    pd.DataFrame({"account_id": val["account_ids"], "label": y, "window_transactions": counts, **averages}
                 ).to_csv(out / "validation_scores.csv", index=False)
    ref = "smote_2250"
    _, _, diffs = paired_sparse_bootstrap(y, averages, sparse, config["bootstrap_repeats"],
                                          config["bootstrap_seed"], config["capacity_k_values"], reference=ref)
    diffs.to_csv(out / "paired_differences.csv", index=False)
    seeds = pd.DataFrame(rows).pivot(index="seed", columns="arm", values="pr_auc_ap")
    gates = []
    for arm in averages:
        if arm == ref:
            continue
        lower = diffs[(diffs.arm == arm) & (diffs.metric == "pr_auc_ap")].iloc[0].lower_95
        gates.append({"arm": arm, **assess_candidate(metrics[arm], metrics[ref], lower,
                                                     (seeds[arm] - seeds[ref]).tolist(), config)})
    pd.DataFrame(gates).to_csv(out / "success_criteria.csv", index=False)
    (out / "metadata.json").write_text(json.dumps({"config": config, "test_evaluated": False,
        "source_sha256": _hash(__file__)}, indent=2), encoding="utf-8")
    print(pd.DataFrame(gates).to_string(), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default="configs/rf_smote_level.yml")
    p.add_argument("--input-dir", default="data/processed")
    p.add_argument("--output-dir", default="data/processed/rf_smote_level")
    a = p.parse_args()
    run(a.config, a.input_dir, a.output_dir)


if __name__ == "__main__":
    main()
