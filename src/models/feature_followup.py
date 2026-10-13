"""Audit inputs, compare feature sets/L1/L2, diagnose ranks and shuffle labels."""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.evaluation.diagnostics import audit_model_inputs, positive_ranks
from src.evaluation.metrics import ranking_metrics
from src.models.train import load_inputs, resample_training, fit_with_budget, run_comparison
from sklearn.exceptions import ConvergenceWarning


def fit_candidate(train, choice, config, y=None, seed=None):
    if seed is None:
        seed = config["seeds"][0]
    y = train["y"] if y is None else y
    X, sampled_y = resample_training(train["X"], y, choice["method"],
                                     int(choice["target_positive_count"]), seed,
                                     config["smote_k_neighbors"])
    return fit_with_budget(X, sampled_y, float(choice["C"]), seed,
                           config["max_iter"], choice["penalty"], config.get("fit_timeout_seconds"))


def run_followup(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    audit = audit_model_inputs(input_dir, config["feature_sets"])
    audit.to_csv(out / "input_audit.csv", index=False)
    print("Input audit passed for train/validation CSV, IDs, labels, columns and train-only transforms.", flush=True)
    summaries, rank_summaries, shuffle_rows = [], [], []
    for feature_set in config["feature_sets"]:
        folder = out / feature_set
        folder.mkdir(parents=True, exist_ok=True)
        grid = {k: v for k, v in config.items() if k not in ["feature_sets", "shuffle_seeds"]}
        grid["feature_set"] = feature_set
        grid_path = folder / "config.yml"
        grid_path.write_text(yaml.safe_dump(grid), encoding="utf-8")
        summary = run_comparison(grid_path, input_dir, folder)
        summary.insert(0, "feature_set", feature_set)
        summaries.append(summary)
        pd.concat(summaries).to_csv(out / "all_validation_summary.csv", index=False)
        train = load_inputs(input_dir, "train", feature_set)
        validation = load_inputs(input_dir, "validation", feature_set)
        for method in config["methods"]:
            choice = summary[summary.method == method].iloc[0]
            model = fit_candidate(train, choice, config)
            scores = model.predict_proba(validation["X"])[:, 1]
            ranked, positives = positive_ranks(validation["y"], scores, validation["account_ids"])
            ranked.head(100).to_csv(folder / f"{method}_top100.csv", index=False)
            positives.to_csv(folder / f"{method}_positive_ranks.csv", index=False)
            pd.DataFrame({"feature": validation["feature_names"],
                          "coefficient": model.coef_[0]}).sort_values(
                              "coefficient", ascending=False).to_csv(folder / f"{method}_coefficients.csv", index=False)
            rank_summaries.append({"feature_set": feature_set, "method": method,
                                   "penalty": choice.penalty, "C": float(choice.C),
                                   "first_positive_rank": float(positives['rank'].min()),
                                   "median_positive_rank": float(positives['rank'].median()),
                                   "nonzero_coefficients": int(np.count_nonzero(model.coef_)),
                                   **ranking_metrics(validation["y"], scores, config["capacity_k_values"])})
        # Freeze each feature set's best mean-AP config; permute original TRAIN
        # labels before sampling. Validation labels and feature inputs stay fixed.
        choice = summary.iloc[0]
        for shuffle_seed in config["shuffle_seeds"]:
            shuffled_y = np.random.default_rng(shuffle_seed).permutation(train["y"])
            try:
                model = fit_candidate(train, choice, config, y=shuffled_y,
                                      seed=config["seeds"][0])
            except (ConvergenceWarning, TimeoutError) as exc:
                shuffle_rows.append({"feature_set": feature_set, "shuffle_seed": shuffle_seed,
                                     "status": "timeout" if isinstance(exc, TimeoutError) else "nonconverged"})
                continue
            scores = model.predict_proba(validation["X"])[:, 1]
            shuffle_rows.append({"feature_set": feature_set, "shuffle_seed": shuffle_seed, "status": "ok",
                                 "method": choice.method, "penalty": choice.penalty,
                                 "C": float(choice.C),
                                 **ranking_metrics(validation["y"], scores, config["capacity_k_values"])})
            print(f"Shuffle {feature_set} seed={shuffle_seed} done", flush=True)
        pd.DataFrame(shuffle_rows).to_csv(out / "label_shuffle.csv", index=False)
        pd.DataFrame(rank_summaries).to_csv(out / "rank_summary.csv", index=False)
    all_summary = pd.concat(summaries, ignore_index=True).sort_values(
        "pr_auc_ap_mean", ascending=False, kind="stable")
    all_summary.to_csv(out / "all_validation_summary.csv", index=False)
    best = all_summary.iloc[0]
    metadata = {"config": config, "test_evaluated": False,
                "best_mean_ap": {k: best[k].item() if hasattr(best[k], "item") else best[k]
                                 for k in ["feature_set", "method", "penalty", "C", "target_positive_count", "pr_auc_ap_mean"]},
                "limitations": ["Selected on validation; no held-out result yet",
                                "5 train-label permutations per feature set are a diagnostic, not proof of no leakage",
                                "No independent label reconstruction or new train snapshot in this round",
                                "Temporal/behavioral features are rule-adjacent; E5 ablation still required",
                                "Seed SD is not a confidence interval"]}
    (out / "followup_metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    report_k = max(config["capacity_k_values"])
    lines = ["# Feature and regularization follow-up", "",
             f"Validation only; train has {int(train['y'].sum())} real positives. Input serialization/join/preprocessing audit passed.",
             f"Each method uses the same C/penalty/seed grid; sampler targets: {config['target_positive_counts']} positive rows.", "",
             f"| Features | Method | Penalty | C | Mean AP | Seed SD | Precision@{report_k} | Recall@{report_k} |",
             "|---|---|---|---:|---:|---:|---:|---:|"]
    for feature_set in config["feature_sets"]:
        for method in config["methods"]:
            r = all_summary[(all_summary.feature_set == feature_set) & (all_summary.method == method)].iloc[0]
            lines.append(f"| {feature_set} | {method} | {r.penalty} | {r.C:g} | {r.pr_auc_ap_mean:.6f} | {r.pr_auc_ap_std:.6f} | {r[f'precision_at_{report_k}_mean']:.4f} | {r[f'recall_at_{report_k}_mean']:.4f} |")
    lines += ["", f"Rank details use seed {config['seeds'][0]} fixed in advance. See rank_summary.csv and each method's positive_ranks.csv.",
              f"Train-label shuffle metrics: label_shuffle.csv. {len(config['shuffle_seeds'])} permutations are a diagnostic, not a leakage guarantee.",
              "Temporal/behavioral features overlap label rules: E5 ablation remains necessary.",
              "Top-K uses expected hits for boundary ties. Rank files give average/min/max ranks for tied scores.",
              "AP means average precision; seed SD is not a confidence interval. Test was not loaded or scored."]
    (out / "comparison.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return all_summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/feature_followup.yml")
    parser.add_argument("--input-dir", default="data/processed")
    parser.add_argument("--output-dir", default="data/processed/feature_followup")
    args = parser.parse_args()
    run_followup(args.config, args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
