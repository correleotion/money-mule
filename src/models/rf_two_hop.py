"""Validation-only RF/SMOTE test of time-respecting 2-hop features (experiment branch).

Run: python -m src.models.rf_two_hop (writes data/processed/rf_two_hop). Test never loaded.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.evaluation.sparse_ranking import sparse_ranking_metrics, paired_sparse_bootstrap
from src.features.two_hop import FEATURE_COLUMNS as HOP, two_hop_features
from src.models.preprocessing import FEATURE_SETS
from src.models.rf_neighbor import RAW_COLUMNS
from src.models.rf_sparse_balance import raw_window_counts, assess_candidate, _hash
from src.models.train import load_inputs, resample_training
from src.models.tree_baselines import make_model

ARM_COLUMNS = {"original": [], "hop2": HOP[:2], "hop3": HOP}


def build_tables(out, input_dir, raw="data/raw", splits=("train", "validation")):
    paths = {s: out / f"{s}_two_hop_features.csv" for s in splits}
    if all(p.exists() for p in paths.values()):
        return {s: pd.read_csv(p, dtype={"account_id": str, "bank_id": str}) for s, p in paths.items()}
    snaps = yaml.safe_load(Path("configs/data.yml").read_text(encoding="utf-8"))["temporal_design"]["snapshots"]
    tx = pd.read_csv(Path(raw) / "HI-Small_Trans.csv", dtype=str)
    tx.columns = RAW_COLUMNS
    tx = tx.drop(columns=["Is Laundering"])
    tx["Timestamp"] = pd.to_datetime(tx["Timestamp"])
    tables = {}
    for split in splits:
        s = snaps[split]
        window = tx.loc[tx["Timestamp"].between(pd.Timestamp(s["observation_start"]), pd.Timestamp(s["observation_end"]))]
        focal = pd.read_csv(Path(input_dir) / f"HI-Small_{split}_all_features.csv", usecols=["account_id"], dtype=str)["account_id"]
        tables[split] = two_hop_features(window, focal)
        tables[split].to_csv(paths[split], index=False)
        print(f"{split}: window rows {len(window)}, focal rows {len(tables[split])}", flush=True)
    return tables


def matrices(tables, hop, arm):
    base = FEATURE_SETS["transaction_temporal_behavior"]
    values = {}
    for split in ("train", "validation"):
        t = tables[split]
        if ARM_COLUMNS[arm]:
            sel = hop[split]
            sel = sel.loc[sel.account_id.isin(t.account_id)]
            if sel.account_id.duplicated().any():
                raise ValueError("Ambiguous account numbers")
            t = t.merge(sel[["account_id"] + ARM_COLUMNS[arm]], on="account_id", how="left", validate="one_to_one")
        values[split] = t[base + ARM_COLUMNS[arm]].apply(pd.to_numeric)
    pipe = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler())
    pipe.fit(values["train"])
    return {s: pipe.transform(v) for s, v in values.items()}


def run(config_path, input_dir, output_dir, raw="data/raw"):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    if config["variants"][0] != "original" or not set(config["variants"]) <= set(ARM_COLUMNS):
        raise ValueError("original first; predeclared arms only")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    hop = build_tables(out, input_dir, raw)
    inputs, tables, counts = {}, {}, {}
    for split in ("train", "validation"):
        inputs[split] = load_inputs(input_dir, split, config["feature_set"])
        t = pd.read_csv(Path(input_dir) / f"HI-Small_{split}_all_features.csv", dtype={"account_id": str})
        counts[split] = raw_window_counts(input_dir, split, inputs[split])
        tables[split] = t.set_index("account_id").loc[inputs[split]["account_ids"]].reset_index()
    y = inputs["validation"]["y"]
    sparse = counts["validation"] <= config["sparse_max_transactions"]
    rows, averages = [], {}
    for arm in config["variants"]:
        mats = matrices(tables, hop, arm)
        if arm == "original":
            for split in inputs:
                np.testing.assert_allclose(mats[split], inputs[split]["X"], rtol=1e-10, atol=1e-10)
        per_seed = []
        for seed in config["seeds"]:
            X, ty = resample_training(mats["train"], inputs["train"]["y"], "smote",
                                      config["smote_target_positive_count"], seed, config["smote_k_neighbors"])
            scores = make_model("random_forest", config, seed, 1).fit(X, ty).predict_proba(mats["validation"])[:, 1]
            per_seed.append(scores)
            row = {"arm": arm, "seed": seed, **sparse_ranking_metrics(y, scores, sparse, config["capacity_k_values"])}
            rows.append(row)
            print(f"{arm} seed={seed}: AP={row['pr_auc_ap']:.6f} hits100={row['hits_at_100']:g} "
                  f"sparseFP100={row['sparse_false_positives_at_100']:g}", flush=True)
        averages[arm] = np.mean(per_seed, axis=0)
    pd.DataFrame(rows).to_csv(out / "per_seed_metrics.csv", index=False)
    metrics = {a: sparse_ranking_metrics(y, s, sparse, config["capacity_k_values"]) for a, s in averages.items()}
    pd.DataFrame([{"arm": a, **m} for a, m in metrics.items()]).to_csv(out / "seed_averaged_metrics.csv", index=False)
    pd.DataFrame({"account_id": inputs["validation"]["account_ids"], "label": y,
                  "window_transactions": counts["validation"], **averages}).to_csv(out / "validation_scores.csv", index=False)
    _, _, diffs = paired_sparse_bootstrap(y, averages, sparse, config["bootstrap_repeats"],
                                          config["bootstrap_seed"], config["capacity_k_values"], reference="original")
    diffs.to_csv(out / "paired_differences.csv", index=False)
    seeds = pd.DataFrame(rows).pivot(index="seed", columns="arm", values="pr_auc_ap")
    gates = []
    for arm in config["variants"][1:]:
        lower = diffs[(diffs.arm == arm) & (diffs.metric == "pr_auc_ap")].iloc[0].lower_95
        gates.append({"arm": arm, **assess_candidate(metrics[arm], metrics["original"], lower,
                                                     (seeds[arm] - seeds.original).tolist(), config)})
    pd.DataFrame(gates).to_csv(out / "success_criteria.csv", index=False)
    (out / "metadata.json").write_text(json.dumps({"config": config, "test_evaluated": False,
        "source_sha256": _hash(__file__)}, indent=2), encoding="utf-8")
    print(pd.DataFrame(gates).to_string(), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default="configs/rf_two_hop.yml")
    p.add_argument("--input-dir", default="data/processed")
    p.add_argument("--output-dir", default="data/processed/rf_two_hop")
    a = p.parse_args()
    run(a.config, a.input_dir, a.output_dir)


if __name__ == "__main__":
    main()
