"""Build Entity/Bank KG feature tables and model inputs (E4b). No model training.

Run from repo root: python -m src.features.kg_tables
Requires notebook 03 outputs (HI-Small_<split>_all_features.csv). Rates are frozen on train.
"""
import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.data.currency import usd_rates
from src.features.kg import FEATURE_COLUMNS, kg_features, load_ownership
from src.features.network import build_account_graph
from src.models.preprocessing import FEATURE_SETS, prepare_model_inputs

FEATURE_SET = "transaction_temporal_behavior_graph_kg"
COLUMNS = ["Timestamp", "From Bank", "From Account", "To Bank", "To Account",
           "Amount Received", "Receiving Currency", "Amount Paid",
           "Payment Currency", "Payment Format", "Is Laundering"]


def main(processed="data/processed", raw="data/raw"):
    snapshots = yaml.safe_load(Path("configs/data.yml").read_text(encoding="utf-8"))["temporal_design"]["snapshots"]
    transactions = pd.read_csv(Path(raw) / "HI-Small_Trans.csv", dtype=str)
    transactions.columns = COLUMNS
    transactions = transactions.drop(columns=["Is Laundering"])
    transactions["Timestamp"] = pd.to_datetime(transactions["Timestamp"])
    for column in ["Amount Received", "Amount Paid"]:
        transactions[column] = transactions[column].astype(float)
    ownership = load_ownership(pd.read_csv(Path(raw) / "HI-Small_accounts.csv", dtype=str))
    rates = usd_rates(transactions, until=snapshots["train"]["observation_end"])
    tables, run = {}, []
    for name, snapshot in snapshots.items():
        base = pd.read_csv(Path(processed) / f"HI-Small_{name}_all_features.csv", dtype={"account_id": str})
        graph = build_account_graph(transactions, snapshot, rates)
        features = kg_features(graph, ownership)
        features = features.loc[features.account_id.isin(base.account_id)]
        if features.account_id.duplicated().any():
            raise ValueError("Ambiguous account numbers in labeled table")
        table = base.merge(features.drop(columns="bank_id"), on="account_id", how="left", validate="one_to_one")
        if table[FEATURE_COLUMNS].isna().any().any() or len(table) != len(base):
            raise ValueError(f"Missing KG features in {name}")
        table.to_csv(Path(processed) / f"HI-Small_{name}_all_features_kg.csv", index=False)
        tables[name] = table
        run.append({"snapshot": name, "rows": len(table), "positives": int(table.label.sum()),
                    "graph_nodes": graph.number_of_nodes()})
        print(run[-1], flush=True)
        del graph
    pipeline, prepared = prepare_model_inputs(tables, FEATURE_SET)
    for name, split in prepared.items():
        np.savez_compressed(Path(processed) / f"HI-Small_{name}_{FEATURE_SET}_model_inputs.npz",
                            X=split["X"].to_numpy(), y=split["y"].to_numpy(),
                            account_ids=split["account_ids"].to_numpy(dtype=str),
                            feature_names=np.array(FEATURE_SETS[FEATURE_SET], dtype=str))
    with open(Path(processed) / f"HI-Small_{FEATURE_SET}_preprocessing.pkl", "wb") as f:
        pickle.dump(pipeline, f)
    (Path(processed) / "HI-Small_kg_run.json").write_text(json.dumps(run, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
