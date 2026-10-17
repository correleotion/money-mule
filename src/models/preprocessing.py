"""Train-only preprocessing for the transaction and Account graph baselines."""
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from src.features.kg import FEATURE_COLUMNS as KG_COLUMNS
from src.features.network import FEATURE_COLUMNS as GRAPH_COLUMNS
from src.features.transaction import FORMATS
from src.features.temporal_behavior import FEATURE_COLUMNS as TEMPORAL_BEHAVIOR_COLUMNS

TRANSACTION_COLUMNS = []
for direction in ["inbound", "outbound"]:
    TRANSACTION_COLUMNS.extend(f"{direction}_{suffix}" for suffix in
                               ["txn_count", "total", "mean", "median", "max", "std", "p25", "p75", "p90"])
TRANSACTION_COLUMNS += ["net_flow", "abs_total_flow", "in_out_amount_ratio"]
TRANSACTION_COLUMNS += [f"format_share_{suffix}" for suffix in FORMATS.values()]
TRANSACTION_COLUMNS += ["currency_count", "cross_currency_share", "rounded_amount_share",
                        "amount_concentration", "self_transfer_count"]
FEATURE_SETS = {"transaction": TRANSACTION_COLUMNS,
                "transaction_graph": TRANSACTION_COLUMNS + GRAPH_COLUMNS,
                "transaction_temporal_behavior": TRANSACTION_COLUMNS + TEMPORAL_BEHAVIOR_COLUMNS,
                "transaction_temporal_behavior_graph": TRANSACTION_COLUMNS + TEMPORAL_BEHAVIOR_COLUMNS + GRAPH_COLUMNS,
                "transaction_temporal_behavior_graph_kg": (TRANSACTION_COLUMNS + TEMPORAL_BEHAVIOR_COLUMNS
                                                           + GRAPH_COLUMNS + KG_COLUMNS)}


def prepare_model_inputs(tables: dict[str, pd.DataFrame], feature_set: str):
    """Return fitted pipeline and X/y/account_ids per split; no model training.

    Median imputation (0 for train-all-missing columns) then standard scaling.
    The fitted pipeline is reused unchanged for validation and test. IDs are
    returned separately for ranking joins, never selected as model inputs.
    """
    columns = FEATURE_SETS[feature_set]
    selected = {}
    for name in ["train", "validation", "test"]:
        table = tables[name]
        if table.empty or table.account_id.isna().any() or table.account_id.duplicated().any():
            raise ValueError(f"Empty table or invalid account IDs in {name}")
        if not table.label.isin([0, 1]).all():
            raise ValueError(f"Invalid labels in {name}")
        values = table[columns].apply(pd.to_numeric, errors="raise")
        if np.isinf(values.to_numpy(dtype=float)).any():
            raise ValueError(f"Infinite feature values in {name}")
        selected[name] = values
    pipeline = make_pipeline(SimpleImputer(strategy="median", keep_empty_features=True),
                             StandardScaler())
    pipeline.fit(selected["train"])
    prepared = {}
    for name, values in selected.items():
        X = pipeline.transform(values)
        if not np.isfinite(X).all() or X.shape[1] != len(columns):
            raise ValueError(f"Invalid transformed features in {name}")
        prepared[name] = {"X": pd.DataFrame(X, columns=columns, index=tables[name].index),
                          "y": tables[name].label.astype("int8").copy(),
                          "account_ids": tables[name].account_id.astype(str).copy()}
    return pipeline, prepared
