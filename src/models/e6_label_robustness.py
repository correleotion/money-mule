"""E6: rebuild labels with the pre-registered Option A positive rule and re-run the E4b model.

Run from repo root: python -m src.models.e6_label_robustness
Option A keeps the Option-B negative/observability rule and changes only the positive rule, so the
evaluation population differs (extra Option-A positives). Validation only, no test scoring.
Compares (1) trained and evaluated on Option A, (2) the Option-B model scored on Option-A validation.
"""
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.data.currency import usd_rates
from src.data.parse_patterns import parse_patterns
from src.evaluation.metrics import ranking_metrics
from src.evaluation.uncertainty import paired_bootstrap
from src.features.kg import kg_features, load_ownership
from src.features.kg_tables import COLUMNS, FEATURE_SET
from src.features.network import build_account_graph, join_network_features, network_features
from src.features.temporal_behavior import temporal_behavior_features
from src.features.transaction import build_transaction_tables
from src.labels.snapshot import build_all_snapshot_labels
from src.models.preprocessing import FEATURE_SETS, prepare_model_inputs
from src.models.train import load_inputs, resample_training
from src.models.tree_ablation import column_sets
from src.models.tree_baselines import METRICS, make_model


def build_tables(raw, snapshots, rule):
    transactions = pd.read_csv(Path(raw) / "HI-Small_Trans.csv", dtype=str)
    transactions.columns = COLUMNS
    transactions = transactions.drop(columns=["Is Laundering"])
    transactions["Timestamp"] = pd.to_datetime(transactions["Timestamp"])
    for column in ["Amount Received", "Amount Paid"]:
        transactions[column] = transactions[column].astype(float)
    attempts = parse_patterns(str(Path(raw) / "HI-Small_Patterns.txt"))
    labels = build_all_snapshot_labels(transactions, attempts, snapshots, positive_rule=rule)
    tables = build_transaction_tables(transactions, snapshots, labels)
    rates = usd_rates(transactions, until=snapshots["train"]["observation_end"])
    ownership = load_ownership(pd.read_csv(Path(raw) / "HI-Small_accounts.csv", dtype=str))
    for name, snapshot in snapshots.items():
        graph = build_account_graph(transactions, snapshot, rates)
        table = join_network_features(tables[name], network_features(graph))
        tb = temporal_behavior_features(transactions, snapshot, rates, table.account_id)
        table = table.merge(tb, left_on="account_id", right_index=True, how="left", validate="one_to_one")
        kg = kg_features(graph, ownership)
        kg = kg.loc[kg.account_id.isin(table.account_id)].drop(columns="bank_id")
        tables[name] = table.merge(kg, on="account_id", how="left", validate="one_to_one")
        del graph
    return tables


def run(config_path="configs/tree_baselines.yml", input_dir="data/processed",
        output_dir="data/processed/e6", raw="data/raw"):
    config = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    snapshots = yaml.safe_load(Path("configs/data.yml").read_text(encoding="utf-8"))["temporal_design"]["snapshots"]
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    ks = tuple(config["capacity_k_values"])
    tables = build_tables(raw, snapshots, "A")
    counts = {n: {"rows": len(t), "positives": int(t.label.sum())} for n, t in tables.items()}
    print("Option A rows/positives:", counts, flush=True)
    _, prepared = prepare_model_inputs(tables, FEATURE_SET)   # train-only fit
    names = FEATURE_SETS[FEATURE_SET]
    # Option-B model, preprocessing and training data come from the saved Option-B inputs.
    with open(Path(input_dir) / f"HI-Small_{FEATURE_SET}_preprocessing.pkl", "rb") as f:
        b_pipeline = pickle.load(f)   # trusted local file
    b_train = load_inputs(input_dir, "train", FEATURE_SET)
    a_val_raw = tables["validation"][names]
    b_val_X = b_pipeline.transform(a_val_raw)
    y_val = prepared["validation"]["y"].to_numpy()
    sets = column_sets()
    spec, rows, scores = config["e6"]["arm"], [], {}
    for set_name in config["e6"]["feature_sets"]:
        idx = [names.index(c) for c in sets[set_name]]
        a_scores, b_scores = [], []
        for seed in config["seeds"]:
            Xa, ya = resample_training(prepared["train"]["X"].to_numpy()[:, idx], prepared["train"]["y"].to_numpy(),
                                       "smote", config["smote_target_positive_count"], seed, config["smote_k_neighbors"])
            a_scores.append(make_model(spec["model"], config, seed, 1).fit(Xa, ya)
                            .predict_proba(prepared["validation"]["X"].to_numpy()[:, idx])[:, 1])
            Xb, yb = resample_training(b_train["X"][:, idx], b_train["y"], "smote",
                                       config["smote_target_positive_count"], seed, config["smote_k_neighbors"])
            b_scores.append(make_model(spec["model"], config, seed, 1).fit(Xb, yb)
                            .predict_proba(b_val_X[:, idx])[:, 1])
        scores[f"{set_name}_trainA"] = np.mean(a_scores, axis=0)
        scores[f"{set_name}_trainB"] = np.mean(b_scores, axis=0)
    rule_col = names.index("unique_all_counterparties")
    scores["E1_ruleB"] = prepared["validation"]["X"].to_numpy()[:, rule_col]
    rng = np.random.default_rng(0)
    randoms = [ranking_metrics(y_val, rng.random(len(y_val)), ks) for _ in range(200)]
    rows.append({"variant": "E0_random", **{m: float(np.mean([r[m] for r in randoms])) for m in METRICS}})
    for name, s in scores.items():
        rows.append({"variant": name, **{m: ranking_metrics(y_val, s, ks)[m] for m in METRICS}})
        print(name, round(rows[-1]["pr_auc_ap"], 4), rows[-1]["hits_at_100"], flush=True)
    pd.DataFrame(rows).to_csv(out / "e6_metrics.csv", index=False)
    diffs = []
    for set_name in config["e6"]["feature_sets"]:
        for cand, ref in [(f"{set_name}_trainA", "E1_ruleB"), (f"{set_name}_trainA", f"{set_name}_trainB")]:
            _, _, d = paired_bootstrap(y_val, {cand: scores[cand], ref: scores[ref]},
                                       config["e6"]["bootstrap_repeats"], 42, ks, reference=ref)
            diffs.append(d[d.metric.isin(["pr_auc_ap", "hits_at_100"])])
    pd.concat(diffs).to_csv(out / "e6_paired_differences.csv", index=False)
    (out / "metadata.json").write_text(json.dumps({"option_a_counts": counts, "test_evaluated": False},
                                                  indent=2), encoding="utf-8")


if __name__ == "__main__":
    run()
