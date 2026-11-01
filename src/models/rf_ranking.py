"""Validation-only test of a ranking objective (experiment branch).

Run: python -m src.models.rf_ranking (writes data/processed/rf_ranking). Test never loaded.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from lightgbm import LGBMClassifier, LGBMRanker

from src.evaluation.sparse_ranking import sparse_ranking_metrics, paired_sparse_bootstrap
from src.models.rf_sparse_balance import raw_window_counts, assess_candidate, _hash
from src.models.train import load_inputs, resample_training
from src.models.tree_baselines import make_model

ARMS = ("rf_ref", "lgbm_binary", "lgbm_rank")


def grouped_order(y, groups, seed):
    """Row order and group sizes; positives and negatives are spread evenly over groups."""
    rng = np.random.default_rng(seed)
    assign = np.empty(len(y), dtype=int)
    for value in (0, 1):
        idx = rng.permutation(np.flatnonzero(y == value))
        assign[idx] = np.arange(len(idx)) % groups
    order = np.argsort(assign, kind="stable")
    return order, np.bincount(assign, minlength=groups)


def fit_scores(arm, config, train, X_val, seed):
    if arm == "rf_ref":
        X, ty = resample_training(train["X"], train["y"], "smote", config["smote_target_positive_count"],
                                  seed, config["smote_k_neighbors"])
        return make_model("random_forest", config, seed, 1).fit(X, ty).predict_proba(X_val)[:, 1]
    if arm == "lgbm_binary":
        model = make_model("lightgbm", config, seed, config["lgbm_binary_positive_weight"])
        return model.fit(train["X"], train["y"]).predict_proba(X_val)[:, 1]
    order, sizes = grouped_order(train["y"], config["rank_groups"], seed)
    model = LGBMRanker(objective="lambdarank", lambdarank_truncation_level=config["rank_truncation_level"],
                       **config["lightgbm"], n_jobs=-1, random_state=seed, verbose=-1)
    model.fit(train["X"][order], train["y"][order], group=sizes)
    return model.predict(X_val)


def run(config_path, input_dir, output_dir):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    train = load_inputs(input_dir, "train", config["feature_set"])
    val = load_inputs(input_dir, "validation", config["feature_set"])
    counts = raw_window_counts(input_dir, "validation", val)
    y = val["y"]
    sparse = counts <= config["sparse_max_transactions"]
    rows, averages = [], {}
    for arm in ARMS:
        per_seed = []
        for seed in config["seeds"]:
            scores = fit_scores(arm, config, train, val["X"], seed)
            per_seed.append(scores)
            row = {"arm": arm, "seed": seed, **sparse_ranking_metrics(y, scores, sparse, config["capacity_k_values"])}
            rows.append(row)
            print(f"{arm} seed={seed}: AP={row['pr_auc_ap']:.6f} hits100={row['hits_at_100']:g} "
                  f"sparseFP100={row['sparse_false_positives_at_100']:g}", flush=True)
        # rank-average so raw lambdarank scores and probabilities are comparable across seeds
        averages[arm] = np.mean([pd.Series(s).rank(pct=True).to_numpy() for s in per_seed], axis=0) \
            if arm == "lgbm_rank" else np.mean(per_seed, axis=0)
    pd.DataFrame(rows).to_csv(out / "per_seed_metrics.csv", index=False)
    metrics = {a: sparse_ranking_metrics(y, s, sparse, config["capacity_k_values"]) for a, s in averages.items()}
    pd.DataFrame([{"arm": a, **m} for a, m in metrics.items()]).to_csv(out / "seed_averaged_metrics.csv", index=False)
    pd.DataFrame({"account_id": val["account_ids"], "label": y, "window_transactions": counts, **averages}
                 ).to_csv(out / "validation_scores.csv", index=False)
    _, _, diffs = paired_sparse_bootstrap(y, averages, sparse, config["bootstrap_repeats"],
                                          config["bootstrap_seed"], config["capacity_k_values"], reference="rf_ref")
    diffs.to_csv(out / "paired_differences.csv", index=False)
    seeds = pd.DataFrame(rows).pivot(index="seed", columns="arm", values="pr_auc_ap")
    gates = []
    for arm in ARMS[1:]:
        lower = diffs[(diffs.arm == arm) & (diffs.metric == "pr_auc_ap")].iloc[0].lower_95
        gates.append({"arm": arm, **assess_candidate(metrics[arm], metrics["rf_ref"], lower,
                                                     (seeds[arm] - seeds["rf_ref"]).tolist(), config)})
    pd.DataFrame(gates).to_csv(out / "success_criteria.csv", index=False)
    (out / "metadata.json").write_text(json.dumps({"config": config, "test_evaluated": False,
        "source_sha256": _hash(__file__)}, indent=2), encoding="utf-8")
    print(pd.DataFrame(gates).to_string(), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default="configs/rf_ranking.yml")
    p.add_argument("--input-dir", default="data/processed")
    p.add_argument("--output-dir", default="data/processed/rf_ranking")
    a = p.parse_args()
    run(a.config, a.input_dir, a.output_dir)


if __name__ == "__main__":
    main()
