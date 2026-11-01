"""Validation-only RF/SMOTE test of one-hop neighbor features (experiment branch).

Run: python -m src.models.rf_neighbor  (writes only to data/processed/rf_neighbor).
Test split is never loaded.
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

from src.data.currency import usd_rates
from src.evaluation.sparse_ranking import sparse_ranking_metrics, paired_sparse_bootstrap
from src.features.neighbor import FEATURE_COLUMNS as NBR, neighbor_features
from src.features.network import build_account_graph
from src.models.preprocessing import FEATURE_SETS
from src.models.rf_sparse_balance import raw_window_counts, assess_candidate, _hash
from src.models.train import load_inputs, resample_training
from src.models.tree_baselines import make_model

RAW_COLUMNS = ["Timestamp", "From Bank", "From Account", "To Bank", "To Account",
               "Amount Received", "Receiving Currency", "Amount Paid",
               "Payment Currency", "Payment Format", "Is Laundering"]
ARM_COLUMNS = {"original": [], "nbr5": NBR, "nbr4": [c for c in NBR if c != "recipient_forward_share"]}


def build_neighbor_tables(out, raw="data/raw", splits=("train", "validation")):
    """Neighbor features per split, cached as CSV. Rates frozen on train."""
    snapshots = yaml.safe_load(Path("configs/data.yml").read_text(encoding="utf-8"))["temporal_design"]["snapshots"]
    paths = {s: out / f"{s}_neighbor_features.csv" for s in splits}
    if all(p.exists() for p in paths.values()):
        return {s: pd.read_csv(p, dtype={"account_id": str, "bank_id": str}) for s, p in paths.items()}
    tx = pd.read_csv(Path(raw) / "HI-Small_Trans.csv", dtype=str)
    tx.columns = RAW_COLUMNS
    tx = tx.drop(columns=["Is Laundering"])
    tx["Timestamp"] = pd.to_datetime(tx["Timestamp"])
    for c in ["Amount Received", "Amount Paid"]:
        tx[c] = tx[c].astype(float)
    rates = usd_rates(tx, until=snapshots["train"]["observation_end"])
    tables = {}
    for split in splits:
        graph = build_account_graph(tx, snapshots[split], rates)
        tables[split] = neighbor_features(graph)
        tables[split].to_csv(paths[split], index=False)
        del graph
    return tables


def arm_matrices(tables, arm, nbr):
    """Join by account_id (one-to-one), fit median/scaler on train only."""
    base = FEATURE_SETS[load_feature_set]
    values = {}
    for split in ("train", "validation"):
        t = tables[split]
        if ARM_COLUMNS[arm]:
            sel = nbr[split]
            sel = sel.loc[sel.account_id.isin(t.account_id)]
            if sel.account_id.duplicated().any():
                raise ValueError("Ambiguous account numbers")
            t = t.merge(sel[["account_id"] + ARM_COLUMNS[arm]], on="account_id", how="left", validate="one_to_one")
        values[split] = t[base + ARM_COLUMNS[arm]].apply(pd.to_numeric)
        if np.isinf(values[split].to_numpy(dtype=float)).any():
            raise ValueError("Infinite feature values")
    pipe = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True), StandardScaler())
    pipe.fit(values["train"])
    return {s: pipe.transform(v) for s, v in values.items()}, base + ARM_COLUMNS[arm]


load_feature_set = "transaction_temporal_behavior"


def run(config_path, input_dir, output_dir, raw="data/raw"):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    if config["variants"][0] != "original" or not set(config["variants"]) <= set(ARM_COLUMNS):
        raise ValueError("original must come first; only predeclared arms allowed")
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    nbr = build_neighbor_tables(out, raw)
    inputs, tables, counts, hashes = {}, {}, {}, {}
    for split in ("train", "validation"):
        inputs[split] = load_inputs(input_dir, split, config["feature_set"])
        path = Path(input_dir) / f"HI-Small_{split}_all_features.csv"
        table = pd.read_csv(path, dtype={"account_id": str})
        counts[split] = raw_window_counts(input_dir, split, inputs[split])
        tables[split] = table.set_index("account_id").loc[inputs[split]["account_ids"]].reset_index()
        hashes[path.name] = _hash(path)
    y = inputs["validation"]["y"]
    sparse = counts["validation"] <= config["sparse_max_transactions"]
    rows, averages = [], {}
    for arm in config["variants"]:
        matrices, names = arm_matrices(tables, arm, nbr)
        if arm == "original":
            for split in inputs:
                np.testing.assert_allclose(matrices[split], inputs[split]["X"], rtol=1e-10, atol=1e-10)
        per_seed = []
        for seed in config["seeds"]:
            X, ty = resample_training(matrices["train"], inputs["train"]["y"], "smote",
                                      config["smote_target_positive_count"], seed, config["smote_k_neighbors"])
            scores = make_model("random_forest", config, seed, 1).fit(X, ty).predict_proba(matrices["validation"])[:, 1]
            per_seed.append(scores)
            row = {"arm": arm, "seed": seed, "features": len(names),
                   **sparse_ranking_metrics(y, scores, sparse, config["capacity_k_values"])}
            rows.append(row)
            print(f"{arm} seed={seed}: AP={row['pr_auc_ap']:.6f} hits100={row['hits_at_100']:g} "
                  f"sparseFP100={row['sparse_false_positives_at_100']:g}", flush=True)
        averages[arm] = np.mean(per_seed, axis=0)
    pd.DataFrame(rows).to_csv(out / "per_seed_metrics.csv", index=False)
    metrics = {a: sparse_ranking_metrics(y, s, sparse, config["capacity_k_values"]) for a, s in averages.items()}
    pd.DataFrame([{"arm": a, **m} for a, m in metrics.items()]).to_csv(out / "seed_averaged_metrics.csv", index=False)
    pd.DataFrame({"account_id": inputs["validation"]["account_ids"], "label": y,
                  "window_transactions": counts["validation"], **averages}).to_csv(out / "validation_scores.csv", index=False)
    draws, intervals, diffs = paired_sparse_bootstrap(y, averages, sparse, config["bootstrap_repeats"],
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
        "input_hashes_sha256": hashes, "source_sha256": _hash(__file__)}, indent=2), encoding="utf-8")
    print(pd.DataFrame(gates).to_string(), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--config", default="configs/rf_neighbor.yml")
    p.add_argument("--input-dir", default="data/processed")
    p.add_argument("--output-dir", default="data/processed/rf_neighbor")
    a = p.parse_args()
    run(a.config, a.input_dir, a.output_dir)


if __name__ == "__main__":
    main()
