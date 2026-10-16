"""Learning curve over the number of real train positives (validation only).

Each run keeps every train negative and a random subset of the real positives,
then applies the fixed best-LR setting (E5 inputs, SMOTE, L1). Preprocessing was
fit once on the full train table and is not refit per subset. Test is never read.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.exceptions import ConvergenceWarning

from src.evaluation.metrics import ranking_metrics
from src.models.robustness import variant_columns
from src.models.train import fit_with_budget, load_inputs, resample_training


def subsample_positives(y, n_positives, rng):
    """Row indices with all negatives and ``n_positives`` positives drawn without replacement."""
    y = np.asarray(y)
    positives = np.flatnonzero(y == 1)
    if not 1 <= n_positives <= len(positives):
        raise ValueError("n_positives must be between 1 and the real positive count")
    chosen = rng.choice(positives, size=n_positives, replace=False)
    return np.sort(np.concatenate([np.flatnonzero(y == 0), chosen]))


def reading(summary):
    """Apply the reading rule fixed in the config before running."""
    level = summary.set_index("train_positives")
    rise = level.loc[45, "ap_mean"] - level.loc[25, "ap_mean"]
    spread = level.loc[25, "ap_sd"]
    if rise > spread and level.loc[35, "ap_mean"] < level.loc[45, "ap_mean"]:
        return "still rising"
    if abs(rise) <= spread:
        return "flat"
    return "unclear"


def run_learning_curve(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    train = load_inputs(input_dir, "train", config["source_feature_set"])
    validation = load_inputs(input_dir, "validation", config["source_feature_set"])
    names = train["feature_names"].tolist()
    columns = variant_columns(names, config["variant"])
    index = [names.index(c) for c in columns]
    X_all, y_all, X_val = train["X"][:, index], train["y"], validation["X"][:, index]
    real = int(y_all.sum())
    rng = np.random.default_rng(config["subset_seed"])
    plan = []
    for n in config["positive_counts"]:
        if n == real:
            plan += [(n, None, seed) for seed in config["full_level_seeds"]]
        else:
            plan += [(n, k, int(rng.integers(2**31))) for k in range(config["subsets_per_level"])]
    runs = []
    for n, subset, seed in plan:
        rows = (np.arange(len(y_all)) if subset is None
                else subsample_positives(y_all, n, np.random.default_rng(seed)))
        # "train_positives", not "positives": ranking_metrics also returns "positives"
        # (the validation count), which would overwrite the level.
        row = {"train_positives": n, "subset": subset, "seed": seed, "features": len(columns)}
        try:
            X, y = resample_training(X_all[rows], y_all[rows], config["method"],
                                     config["target_positive_count"], seed,
                                     config["smote_k_neighbors"])
            model = fit_with_budget(X, y, config["C"], seed, config["max_iter"],
                                    config["penalty"], config.get("fit_timeout_seconds"))
        except (ConvergenceWarning, TimeoutError) as exc:
            row["status"] = "timeout" if isinstance(exc, TimeoutError) else "nonconverged"
        else:
            scores = model.predict_proba(X_val)[:, 1]
            row.update({"status": "ok", "nonzero_coefficients": int(np.count_nonzero(model.coef_)),
                        **ranking_metrics(validation["y"], scores, config["capacity_k_values"])})
            row["train_positives"] = n
        runs.append(row)
        pd.DataFrame(runs).to_csv(out / "learning_curve_runs.csv", index=False)
        print(row.get("status"), n, subset, round(row.get("pr_auc_ap", float("nan")), 6), flush=True)
    frame = pd.DataFrame(runs)
    ok = frame[frame.status == "ok"]
    summary = ok.groupby("train_positives").agg(
        runs=("pr_auc_ap", "size"), ap_mean=("pr_auc_ap", "mean"), ap_sd=("pr_auc_ap", "std"),
        ap_min=("pr_auc_ap", "min"), ap_max=("pr_auc_ap", "max"),
        hits100_mean=("hits_at_100", "mean"), hits100_min=("hits_at_100", "min"),
        hits100_max=("hits_at_100", "max")).reset_index()
    summary["planned_runs"] = frame.groupby("train_positives").size().values
    summary.to_csv(out / "learning_curve_summary.csv", index=False)
    result = {"reading": reading(summary) if summary.train_positives.tolist() == [15, 25, 35, 45]
              and (summary.runs == summary.planned_runs).all() else "incomplete",
              "statuses": frame.status.value_counts().to_dict()}
    (out / "learning_curve_result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return frame, summary, result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/learning_curve.yml")
    parser.add_argument("--input-dir", default="data/processed")
    parser.add_argument("--output-dir", default="data/processed/learning_curve")
    args = parser.parse_args()
    _, summary, result = run_learning_curve(args.config, args.input_dir, args.output_dir)
    print(summary.round(6).to_string(index=False))
    print(result)


if __name__ == "__main__":
    main()
