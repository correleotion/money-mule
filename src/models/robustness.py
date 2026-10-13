"""Fixed-setting E5/cleaning, validation uncertainty and targeted budget retries."""
import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import yaml
from sklearn.exceptions import ConvergenceWarning

from src.evaluation.diagnostics import positive_ranks
from src.evaluation.metrics import ranking_metrics
from src.evaluation.uncertainty import paired_bootstrap
from src.features.temporal_behavior import BEHAVIORAL_COLUMNS
from src.models.train import load_inputs, resample_training, fit_with_budget


def variant_columns(columns, variant):
    if variant not in {"original", "cleaned", "e5", "e5_cleaned"}:
        raise ValueError("Unknown ablation variant")
    remove = set()
    if variant in {"e5", "e5_cleaned"}:
        remove.update(BEHAVIORAL_COLUMNS)
        remove.update(["inbound_txn_count", "outbound_txn_count"])
    if variant in {"cleaned", "e5_cleaned"}:
        remove.update(["format_share_reinvestment", "pass_through_ratio", "txn_per_hour"])
    return [c for c in columns if c not in remove]


def fit_scores(train, validation, columns, method, seed, config, c=None, penalty=None):
    indices = [train["feature_names"].tolist().index(c) for c in columns]
    X, y = resample_training(train["X"][:, indices], train["y"], method,
                             config["target_positive_count"], seed, config["smote_k_neighbors"])
    model = fit_with_budget(X, y, config["C"] if c is None else c, seed,
                            config["max_iter"], config["penalty"] if penalty is None else penalty,
                            config.get("fit_timeout_seconds"))
    return model, model.predict_proba(validation["X"][:, indices])[:, 1]


def run_robustness(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    train = load_inputs(input_dir, "train", config["source_feature_set"])
    validation = load_inputs(input_dir, "validation", config["source_feature_set"])
    names = train["feature_names"].tolist()
    # Cleaning choices are verified against train only, before sampling.
    at = {name: i for i, name in enumerate(names)}
    assert np.ptp(train["X"][:, at["format_share_reinvestment"]]) == 0
    np.testing.assert_allclose(train["X"][:, at["pass_through_ratio"]],
                               train["X"][:, at["forwarded_within_24h"]], atol=1e-10)
    np.testing.assert_allclose(train["X"][:, at["txn_per_hour"]],
                               train["X"][:, at["txn_per_day"]], atol=1e-10)
    runs, cached = [], {}
    for variant in config["variants"]:
        columns = variant_columns(names, variant)
        folder = out / variant
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "feature_columns.json").write_text(json.dumps(columns, indent=2), encoding="utf-8")
        for method in config["methods"]:
            for seed in config["seeds"]:
                row = {"variant": variant, "method": method, "seed": seed, "features": len(columns)}
                try:
                    model, scores = fit_scores(train, validation, columns, method, seed, config)
                except (ConvergenceWarning, TimeoutError) as exc:
                    row["status"] = "timeout" if isinstance(exc, TimeoutError) else "nonconverged"
                else:
                    row.update({"status": "ok", "nonzero_coefficients": int(np.count_nonzero(model.coef_)),
                                **ranking_metrics(validation["y"], scores, config["capacity_k_values"])})
                    if seed == config["seeds"][0]:
                        cached[(variant, method)] = scores
                        joblib.dump(model, folder / f"{method}_model.joblib")
                        ranked, positive = positive_ranks(validation["y"], scores, validation["account_ids"])
                        ranked.to_csv(folder / f"{method}_validation_scores.csv", index=False)
                        positive.to_csv(folder / f"{method}_positive_ranks.csv", index=False)
                        pd.DataFrame({"feature": columns, "coefficient": model.coef_[0]}).to_csv(
                            folder / f"{method}_coefficients.csv", index=False)
                runs.append(row)
                pd.DataFrame(runs).to_csv(out / "ablation_runs.csv", index=False)
                print(f"{variant} {method} seed={seed} {row['status']} AP={row.get('pr_auc_ap', float('nan')):.6f}", flush=True)
    runs = pd.DataFrame(runs)
    complete = runs[runs.status == "ok"].groupby(["variant", "method"]).filter(
        lambda group: len(group) == len(config["seeds"]))
    metrics = [c for c in runs if c == "pr_auc_ap" or "_at_" in c]
    summary = complete.groupby(["variant", "method"], sort=False)[metrics].agg(["mean", "std"])
    summary.columns = [f"{name}_{stat}" for name, stat in summary.columns]
    summary = summary.reset_index().sort_values("pr_auc_ap_mean", ascending=False, kind="stable")
    summary.to_csv(out / "ablation_summary.csv", index=False)
    # Freeze method=SMOTE for paired feature-removal comparison; do not choose
    # a different method per variant inside the bootstrap analysis.
    score_sets = {variant: cached[(variant, "smote")] for variant in config["variants"]
                  if (variant, "smote") in cached}
    print("Computing paired stratified account bootstrap...", flush=True)
    draws, intervals, delta = paired_bootstrap(validation["y"], score_sets,
        repeats=config["bootstrap_repeats"], seed=config["bootstrap_seed"],
        k_values=config["capacity_k_values"], reference="original")
    draws.to_csv(out / "bootstrap_draws.csv", index=False)
    intervals.to_csv(out / "bootstrap_intervals.csv", index=False)
    delta.to_csv(out / "paired_differences.csv", index=False)
    # Inspect positives missed by the original winner at the largest review K.
    _, positives = positive_ranks(validation["y"], score_sets["original"], validation["account_ids"])
    table = pd.read_csv(Path(input_dir) / "HI-Small_validation_all_features.csv", dtype={"account_id": str})
    positive_details = positives.merge(table.drop(columns="label"), on="account_id", validate="one_to_one")
    review_k = max(config["capacity_k_values"])
    positive_details["outside_review_budget"] = positive_details.rank_min > review_k
    positive_details.to_csv(out / "positive_error_analysis.csv", index=False)
    groups = positive_details.groupby("outside_review_budget")[names].median().T
    groups.columns = [f"outside_top{review_k}" if v else f"inside_top{review_k}" for v in groups.columns]
    groups.to_csv(out / "positive_group_medians.csv")
    if config.get("patterns_path"):
        from src.evaluation.error_analysis import enrich_error_analysis, analyze_variant_errors
        enrich_error_analysis(out, config["patterns_path"], config["data_config_path"])
        analyze_variant_errors(out, input_dir, config["patterns_path"], config["data_config_path"], review_k)
    retries = []
    for candidate in config.get("retry_candidates", []):
        t = load_inputs(input_dir, "train", candidate["feature_set"])
        v = load_inputs(input_dir, "validation", candidate["feature_set"])
        for seed in config["seeds"]:
            row = {**candidate, "seed": seed}
            try:
                model, scores = fit_scores(t, v, t["feature_names"].tolist(), candidate["method"], seed,
                                           config, c=candidate["C"], penalty=candidate["penalty"])
            except (ConvergenceWarning, TimeoutError) as exc:
                row["status"] = "timeout" if isinstance(exc, TimeoutError) else "nonconverged"
            else:
                row.update({"status": "ok", **ranking_metrics(v["y"], scores, config["capacity_k_values"])})
            retries.append(row)
            pd.DataFrame(retries).to_csv(out / "budget_retries.csv", index=False)
            print(f"Retry {candidate['feature_set']} {candidate['method']} {candidate['penalty']} seed={seed}: {row['status']}", flush=True)
    metadata = {"config": config, "test_evaluated": False,
                "train_positives": int(train["y"].sum()), "validation_positives": int(validation["y"].sum()),
                "removed_e5": BEHAVIORAL_COLUMNS + ["inbound_txn_count", "outbound_txn_count"],
                "interval_scope": "95% percentile, paired class-stratified IID validation-account bootstrap; frozen seed-42 SMOTE models",
                "limitations": ["Conditional on selected models and observed prevalence; excludes training/selection uncertainty",
                                "Does not model graph/time correlation between accounts",
                                "E5 removes flagged columns, not every possible correlated proxy",
                                "Targeted retries are not a full repeat of all 34 timeouts",
                                "No new train snapshot or additional real positive data"]}
    (out / "metadata.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="configs/robustness.yml")
    parser.add_argument("--input-dir", default="data/processed")
    parser.add_argument("--output-dir", default="data/processed/robustness")
    args = parser.parse_args()
    run_robustness(args.config, args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
