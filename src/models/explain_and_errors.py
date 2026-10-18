"""Error analysis, SHAP explanations and label-shuffle diagnostics for the frozen final model.

Run from repo root: python -m src.models.explain_and_errors
Validation only. The final model (E3 RF + SMOTE 2,250) was frozen before the test run.
SHAP describes what the model uses, not causal drivers. Typology metadata is post-hoc analysis only
and is never a model input. Seed-averaged scores from tree_uncertainty are reused for ranks.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import shap
import yaml

from src.evaluation.diagnostics import positive_ranks
from src.evaluation.error_analysis import enrich_error_analysis
from src.evaluation.metrics import ranking_metrics
from src.models.train import load_inputs, resample_training
from src.models.tree_ablation import SOURCE, column_sets
from src.models.tree_baselines import make_model


def error_analysis(config, input_dir, out):
    final = config["final_model"]
    scores = pd.read_csv(Path(input_dir) / "tree_uncertainty" / "seed_averaged_scores.csv",
                         dtype={"Unnamed: 0": str}).set_index("Unnamed: 0")[final["name"]]
    validation = load_inputs(input_dir, "validation", SOURCE)
    assert (scores.index.to_numpy() == validation["account_ids"]).all()
    ranked, positives = positive_ranks(validation["y"], scores.to_numpy(), validation["account_ids"])
    table = pd.read_csv(Path(input_dir) / "HI-Small_validation_all_features_kg.csv", dtype={"account_id": str})
    details = positives.merge(table.drop(columns="label"), on="account_id", validate="one_to_one")
    details["outside_review_budget"] = details.rank_min > config["review_k"]
    details.to_csv(out / "positive_error_analysis.csv", index=False)
    enrich_error_analysis(out, "data/raw/HI-Small_Patterns.txt", "configs/data.yml")
    details = pd.read_csv(out / "positive_error_analysis.csv", dtype={"account_id": str})
    compare = ["inbound_txn_count", "outbound_txn_count", "unique_all_counterparties", "abs_total_flow",
               "forwarded_within_24h", "txn_per_day", "component_size"]
    summary = details.groupby("outside_review_budget")[compare].median().T
    summary.columns = ["captured_median" if not c else "missed_median" for c in summary.columns]
    summary.to_csv(out / "captured_vs_missed_medians.csv")
    return details


def shap_explanations(config, input_dir, out):
    final, cfg = config["final_model"], config["shap"]
    columns = column_sets()[final["feature_set"]]
    train = load_inputs(input_dir, "train", SOURCE)
    validation = load_inputs(input_dir, "validation", SOURCE)
    names = train["feature_names"].tolist()
    idx = [names.index(c) for c in columns]
    X, y = resample_training(train["X"][:, idx], train["y"], "smote",
                             config["smote_target_positive_count"], cfg["seed"], config["smote_k_neighbors"])
    model = make_model(final["model"], config, cfg["seed"], 1).fit(X, y)
    Xv, yv, ids = validation["X"][:, idx], validation["y"], validation["account_ids"]
    scores = model.predict_proba(Xv)[:, 1]
    rng = np.random.default_rng(cfg["seed"])
    top = np.argsort(-scores)[:config["review_k"]]
    sample = np.unique(np.concatenate([np.flatnonzero(yv == 1), top,
                                       rng.choice(np.flatnonzero(yv == 0), cfg["negative_sample"], replace=False)]))
    values = shap.TreeExplainer(model).shap_values(Xv[sample])
    values = values[..., 1] if values.ndim == 3 else values      # class-1 contributions
    pos_mask = yv[sample] == 1
    pd.DataFrame({"feature": columns,
                  "mean_abs_shap_all_sample": np.abs(values).mean(0),
                  "mean_abs_shap_positives": np.abs(values[pos_mask]).mean(0),
                  "mean_signed_shap_positives": values[pos_mask].mean(0)}
                 ).sort_values("mean_abs_shap_all_sample", ascending=False).to_csv(out / "shap_global.csv", index=False)
    cases = []
    ranks = {i: r for r, i in enumerate(np.argsort(-scores), start=1)}
    top_rows = sorted(np.flatnonzero(np.isin(sample, top[:cfg["top_cases"]])), key=lambda r: ranks[sample[r]])
    for row in top_rows:
        order = np.argsort(-np.abs(values[row]))[:5]
        cases.append({"account_id": ids[sample[row]], "rank": ranks[sample[row]], "label": int(yv[sample[row]]),
                      "score": float(scores[sample[row]]),
                      "top_reasons": "; ".join(f"{columns[j]} ({'+' if values[row, j] > 0 else '-'}{abs(values[row, j]):.3f}, z={Xv[sample[row], j]:.1f})"
                                               for j in order)})
    pd.DataFrame(cases).to_csv(out / "shap_top_cases.csv", index=False)
    return pd.read_csv(out / "shap_global.csv")


def label_shuffle(config, input_dir, out):
    cfg = config["shuffle"]
    train = load_inputs(input_dir, "train", SOURCE)
    validation = load_inputs(input_dir, "validation", SOURCE)
    names = train["feature_names"].tolist()
    sets = column_sets()
    rows = []
    for set_name in cfg["feature_sets"]:
        idx = [names.index(c) for c in sets[set_name]]
        for repeat in range(cfg["repeats"] + 1):
            y = train["y"].copy()
            kind = "actual"
            if repeat:
                y = np.random.default_rng(1000 + repeat).permutation(y)   # same class counts, no signal
                kind = "shuffled"
            X, yt = resample_training(train["X"][:, idx], y, "smote", config["smote_target_positive_count"],
                                      42, config["smote_k_neighbors"])
            scores = make_model("random_forest", config, 42, 1).fit(X, yt).predict_proba(validation["X"][:, idx])[:, 1]
            r = ranking_metrics(validation["y"], scores, tuple(config["capacity_k_values"]))
            rows.append({"feature_set": set_name, "labels": kind, "repeat": repeat,
                         "pr_auc_ap": r["pr_auc_ap"], "hits_at_100": r["hits_at_100"]})
            print(rows[-1], flush=True)
    table = pd.DataFrame(rows)
    table.to_csv(out / "label_shuffle.csv", index=False)
    return table


def main():
    config = yaml.safe_load(Path("configs/tree_baselines.yml").read_text(encoding="utf-8"))
    out = Path("data/processed/explain")
    out.mkdir(parents=True, exist_ok=True)
    error_analysis(config, "data/processed", out)
    shap_explanations(config, "data/processed", out)
    label_shuffle(config, "data/processed", out)
    (out / "metadata.json").write_text(json.dumps({"final_model": config["final_model"],
                                                   "test_evaluated": False}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
