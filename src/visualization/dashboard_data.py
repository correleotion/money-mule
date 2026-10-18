"""Data helpers for the Streamlit dashboard (validation snapshot only; never the test split)."""
from pathlib import Path

import numpy as np
import pandas as pd
import shap
import yaml

from src.data.currency import usd_rates
from src.features.kg_tables import COLUMNS
from src.features.network import build_account_graph
from src.models.train import load_inputs, resample_training
from src.models.tree_ablation import SOURCE, column_sets
from src.models.tree_baselines import make_model

PROCESSED = Path("data/processed")


def load_config():
    return yaml.safe_load(Path("configs/tree_baselines.yml").read_text(encoding="utf-8"))


def load_snapshot(name="validation"):
    return yaml.safe_load(Path("configs/data.yml").read_text(encoding="utf-8"))["temporal_design"]["snapshots"][name]


def alert_queue():
    """Validation accounts ranked by the frozen final model (E3 RF + SMOTE 2,250, seed-averaged)."""
    name = load_config()["final_model"]["name"]
    scores = pd.read_csv(PROCESSED / "tree_uncertainty" / "seed_averaged_scores.csv",
                         dtype={"Unnamed: 0": str}).set_index("Unnamed: 0")[name]
    table = pd.read_csv(PROCESSED / "HI-Small_validation_all_features_kg.csv", dtype={"account_id": str})
    table = table.merge(scores.rename("score"), left_on="account_id", right_index=True,
                        validate="one_to_one")
    table["rank"] = table.score.rank(ascending=False, method="min").astype(int)
    table["percentile"] = 1 - (table["rank"] - 1) / len(table)
    return table.sort_values("rank").reset_index(drop=True)


def capacity_curve(queue, ks=(25, 50, 100, 250, 500, 1000)):
    positives = int(queue.label.sum())
    rows = []
    for k in ks:
        hits = int(queue.nsmallest(k, "rank").label.sum())
        rows.append({"review_k": k, "proxy_positives_found": hits,
                     "precision": hits / k, "recall": hits / positives})
    return pd.DataFrame(rows)


def load_transactions(raw="data/raw"):
    transactions = pd.read_csv(Path(raw) / "HI-Small_Trans.csv", dtype=str)
    transactions.columns = COLUMNS
    transactions = transactions.drop(columns=["Is Laundering"])
    transactions["Timestamp"] = pd.to_datetime(transactions["Timestamp"])
    for column in ["Amount Received", "Amount Paid"]:
        transactions[column] = transactions[column].astype(float)
    return transactions


def frozen_rates(transactions):
    return usd_rates(transactions, until=load_snapshot("train")["observation_end"])


def account_window(transactions, account_id, snapshot):
    window = transactions.loc[transactions.Timestamp.between(pd.Timestamp(snapshot["observation_start"]),
                                                             pd.Timestamp(snapshot["observation_end"]))]
    return window.loc[(window["From Account"] == account_id) | (window["To Account"] == account_id)] \
        .sort_values("Timestamp")


def ego_graph(transactions, account_id, snapshot, rates):
    """One-hop graph around the account from the observation window (edges among neighbors kept)."""
    window = transactions.loc[transactions.Timestamp.between(pd.Timestamp(snapshot["observation_start"]),
                                                             pd.Timestamp(snapshot["observation_end"]))]
    own = window.loc[(window["From Account"] == account_id) | (window["To Account"] == account_id)]
    focal = {(r["From Bank"], r["From Account"]) for _, r in own.iterrows() if r["From Account"] == account_id} | \
            {(r["To Bank"], r["To Account"]) for _, r in own.iterrows() if r["To Account"] == account_id}
    if len(focal) != 1:
        raise ValueError("Account not observed, or ambiguous across banks")
    nodes = {(r["From Bank"], r["From Account"]) for _, r in own.iterrows()} | \
            {(r["To Bank"], r["To Account"]) for _, r in own.iterrows()}
    node_accounts = {account for _, account in nodes}
    local = window.loc[window["From Account"].isin(node_accounts) & window["To Account"].isin(node_accounts)]
    return build_account_graph(local, snapshot, rates), next(iter(focal))


def fit_final_model(seed=42):
    config = load_config()
    final = config["final_model"]
    columns = column_sets()[final["feature_set"]]
    train = load_inputs(PROCESSED, "train", SOURCE)
    names = train["feature_names"].tolist()
    idx = [names.index(c) for c in columns]
    X, y = resample_training(train["X"][:, idx], train["y"], "smote",
                             config["smote_target_positive_count"], seed, config["smote_k_neighbors"])
    return make_model(final["model"], config, seed, 1).fit(X, y), columns, idx


def explain_account(model, columns, idx, account_id, top=8):
    validation = load_inputs(PROCESSED, "validation", SOURCE)
    row = np.flatnonzero(validation["account_ids"] == account_id)
    if len(row) != 1:
        raise ValueError("Account not in the validation snapshot")
    x = validation["X"][row][:, idx]
    values = shap.TreeExplainer(model).shap_values(x)
    values = values[..., 1] if values.ndim == 3 else values
    table = pd.DataFrame({"feature": columns, "shap_contribution": values[0],
                          "standardized_value": x[0]})
    return table.reindex(table.shap_contribution.abs().sort_values(ascending=False).index).head(top)
