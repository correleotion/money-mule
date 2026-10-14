"""Validation-only SMOTE vs class weight comparison with distortion checks.

Run from repo root: python -m src.models.balance_comparison
Each positive level is matched: samplers create that many positive rows, while
class_weight gives the real positives weight = level / real positives.
Never loads test inputs.
"""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import yaml
from scipy.stats import spearmanr
from sklearn.exceptions import ConvergenceWarning

from src.evaluation.diagnostics import positive_ranks
from src.evaluation.metrics import ranking_metrics
from src.models.robustness import variant_columns
from src.models.train import fit_with_budget, load_inputs, resample_training


def synthetic_constraint_violations(real_raw, synthetic_raw, columns, tolerance=1e-6):
    """Share of synthetic rows breaking integer/binary constraints seen in real train.

    Integer columns are those whose real train values are all whole numbers;
    binary columns additionally only take 0/1. Inputs are unscaled values.
    """
    integer = np.all(np.abs(real_raw - np.round(real_raw)) < tolerance, axis=0)
    binary = integer & np.all(np.isin(np.round(real_raw), [0, 1]), axis=0)
    fractional = np.abs(synthetic_raw - np.round(synthetic_raw)) >= tolerance
    rows = max(len(synthetic_raw), 1)
    return {"integer_columns": int(integer.sum()), "binary_columns": int(binary.sum()),
            "synthetic_rows": len(synthetic_raw),
            "share_fractional_integer": float(fractional[:, integer].any(axis=1).sum() / rows),
            "share_fractional_binary": float(fractional[:, binary].any(axis=1).sum() / rows),
            "fractional_integer_columns": [c for c, bad in zip(np.array(columns)[integer],
                                           fractional[:, integer].any(axis=0)) if bad]}


def _training_data(X, y, method, target, seed, k_neighbors):
    """Return rows and LR class_weight for one matched positive level."""
    if method == "baseline":
        return X, y, None
    if method == "class_weight":
        return X, y, {0: 1.0, 1: target / int(y.sum())}
    X_res, y_res = resample_training(X, y, method, target, seed, k_neighbors)
    return X_res, y_res, None


def _coefficient_drift(coefficients):
    """Compare each level with the same method's smallest level (same variant/seed)."""
    rows = []
    keys = ["variant", "method", "seed"]
    for (variant, method, seed), group in coefficients.groupby(keys):
        wide = group.pivot(index="feature", columns="target_positive_count", values="coefficient")
        reference = wide.columns.min()
        top_ref = set(wide[reference].abs().nlargest(10).index)
        for target in wide.columns:
            a, b = wide[reference], wide[target]
            rho = (1.0 if target == reference else spearmanr(a, b).statistic
                   if a.std() > 0 and b.std() > 0 else np.nan)
            rows.append({"variant": variant, "method": method, "seed": seed,
                         "target_positive_count": target, "reference_target": reference,
                         "coef_spearman_vs_reference": rho,
                         "top10_overlap_vs_reference": len(top_ref & set(
                             wide[target].abs().nlargest(10).index)) / 10})
    return pd.DataFrame(rows)


def run_balance_comparison(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    train = load_inputs(input_dir, "train", config["source_feature_set"])
    validation = load_inputs(input_dir, "validation", config["source_feature_set"])
    # Deliberately do not load or score test during this comparison.
    names = train["feature_names"].tolist()
    scaler = joblib.load(config["preprocessing_path"])[-1] if config.get("preprocessing_path") else None
    k_values = config["capacity_k_values"]
    real_positives = int(train["y"].sum())
    runs, coefficients, violations = [], [], []
    for variant in config["variants"]:
        columns = variant_columns(names, variant)
        idx = [names.index(c) for c in columns]
        X_train, X_val = train["X"][:, idx], validation["X"][:, idx]
        for method in config["methods"]:
            targets = [real_positives] if method == "baseline" else config["target_positive_counts"]
            for target in targets:
                for seed in config["seeds"]:
                    X, y, weight = _training_data(X_train, train["y"], method, target, seed,
                                                  config["smote_k_neighbors"])
                    row = {"variant": variant, "features": len(columns), "method": method,
                           "target_positive_count": target, "seed": seed,
                           "train_rows": len(y), "train_positive_rows": int(y.sum()),
                           "positive_weight": weight[1] if weight else 1.0}
                    if method == "smote" and scaler is not None and seed == config["seeds"][0]:
                        raw = lambda Z: Z * scaler.scale_[idx] + scaler.mean_[idx]
                        check = synthetic_constraint_violations(
                            raw(X_train), raw(X[len(X_train):]), columns)
                        violations.append({"variant": variant, "target_positive_count": target,
                                           **check, "fractional_integer_columns":
                                           "|".join(check["fractional_integer_columns"])})
                    try:
                        model = fit_with_budget(X, y, config["C"], seed, config["max_iter"],
                                                config["penalty"], config.get("fit_timeout_seconds"),
                                                class_weight=weight)
                    except (ConvergenceWarning, TimeoutError) as exc:
                        row["status"] = "timeout" if isinstance(exc, TimeoutError) else "nonconverged"
                    else:
                        scores = model.predict_proba(X_val)[:, 1]
                        _, positive = positive_ranks(validation["y"], scores, validation["account_ids"])
                        row.update({"status": "ok",
                                    "nonzero_coefficients": int(np.count_nonzero(model.coef_)),
                                    "median_positive_rank": float(positive["rank"].median()),
                                    "mean_validation_score": float(scores.mean()),
                                    "mean_positive_score": float(scores[validation["y"] == 1].mean()),
                                    **ranking_metrics(validation["y"], scores, k_values)})
                        coefficients.append(pd.DataFrame(
                            {"variant": variant, "method": method, "target_positive_count": target,
                             "seed": seed, "feature": columns, "coefficient": model.coef_[0]}))
                    runs.append(row)
                    pd.DataFrame(runs).to_csv(out / "balance_runs.csv", index=False)
                    print(f"{variant} {method} target={target} seed={seed} {row['status']} "
                          f"AP={row.get('pr_auc_ap', float('nan')):.6f}", flush=True)
                    del X, y
    runs = pd.DataFrame(runs)
    coefficients = pd.concat(coefficients, ignore_index=True)
    coefficients.to_csv(out / "coefficients.csv", index=False)
    drift = _coefficient_drift(coefficients[coefficients.method != "baseline"])
    drift.to_csv(out / "coefficient_drift.csv", index=False)
    pd.DataFrame(violations).to_csv(out / "smote_constraint_violations.csv", index=False)
    keys = ["variant", "method", "target_positive_count"]
    complete = runs[runs.status == "ok"].groupby(keys).filter(
        lambda group: len(group) == len(config["seeds"]))
    metrics = ["pr_auc_ap", f"recall_at_{max(k_values)}", "median_positive_rank", "mean_validation_score",
               "nonzero_coefficients"] + [f"hits_at_{k}" for k in k_values]
    summary = complete.groupby(keys)[metrics].agg(["mean", "std"])
    summary.columns = [f"{name}_{stat}" for name, stat in summary.columns]
    summary = summary.reset_index().merge(
        drift.groupby(keys)[["coef_spearman_vs_reference", "top10_overlap_vs_reference"]]
        .mean().reset_index(), on=keys, how="left")
    summary.to_csv(out / "balance_summary.csv", index=False)
    metadata = {"config": config, "test_evaluated": False,
                "train_positives": real_positives, "train_negatives": int((train["y"] == 0).sum()),
                "validation_positives": int(validation["y"].sum()),
                "nonconverged_runs": int((runs.status == "nonconverged").sum()),
                "timeout_runs": int((runs.status == "timeout").sum()),
                "notes": ["class_weight positive weight = target / real positives (matched balance)",
                          "Synthetic/repeated rows add no new real positive accounts",
                          "Coefficient drift compares each level with the smallest level, same seed",
                          "Seed SD is not a confidence interval"]}
    (out / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/balance_comparison.yml")
    parser.add_argument("--input-dir", default="data/processed")
    parser.add_argument("--output-dir", default="data/processed/balance_comparison")
    args = parser.parse_args()
    run_balance_comparison(args.config, args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
