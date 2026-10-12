"""Cutoff-safe Account transaction graph and six topology features.

See docs/feature_dictionary.md Section 4.
"""

from collections.abc import Mapping

import networkx as nx
import numpy as np
import pandas as pd

from src.data.currency import add_usd_amounts

FEATURE_COLUMNS = ["unique_inbound_counterparties", "unique_outbound_counterparties",
                   "unique_all_counterparties", "fan_imbalance",
                   "reciprocal_edge_share", "component_size"]


def build_account_graph(transactions: pd.DataFrame, snapshot: Mapping[str, str],
                        rates: pd.Series) -> nx.DiGraph:
    """Aggregate observed transfers; nodes are (bank_id, account_id) strings.

    total_usd is sender-paid volume; total_received_usd preserves receiver
    volume separately. Frozen train FX rates must be supplied by the caller.
    Only the allowlisted ledger fields can enter this graph.
    """
    timestamps = pd.to_datetime(transactions["Timestamp"], errors="raise", format="mixed")
    start, end = map(pd.Timestamp, (snapshot["observation_start"], snapshot["observation_end"]))
    if start > end:
        raise ValueError("Observation start must not exceed end")
    keys = ["From Bank", "From Account", "To Bank", "To Account"]
    columns = keys + ["Amount Paid", "Amount Received", "Payment Currency", "Receiving Currency"]
    window = transactions.loc[timestamps.between(start, end), columns].copy()
    if window[keys].isna().any().any():
        raise ValueError("Missing bank/account identifiers")
    window[keys] = window[keys].astype(str)
    if window[keys].eq("").any().any():
        raise ValueError("Empty bank/account identifiers")
    for column in ["Amount Paid", "Amount Received"]:
        window[column] = pd.to_numeric(window[column], errors="raise")
        if not np.isfinite(window[column]).all() or (window[column] < 0).any():
            raise ValueError(f"Invalid amounts in {column}")
    if not np.isfinite(rates).all() or (rates <= 0).any():
        raise ValueError("USD rates must be finite and positive")
    window = add_usd_amounts(window, rates)
    graph = nx.DiGraph(observation_start=str(start), observation_end=str(end))
    graph.add_nodes_from(zip(window["From Bank"], window["From Account"]))
    graph.add_nodes_from(zip(window["To Bank"], window["To Account"]))
    self_transfer = window["From Bank"].eq(window["To Bank"]) & window["From Account"].eq(window["To Account"])
    edges = window.loc[~self_transfer].groupby(keys, sort=False).agg(
        txn_count=("Amount Paid USD", "size"),
        total_usd=("Amount Paid USD", "sum"),
        total_received_usd=("Amount Received USD", "sum"),
    )
    for (from_bank, sender, to_bank, receiver), count, paid, received in edges.itertuples(name=None):
        graph.add_edge((from_bank, sender), (to_bank, receiver),
                       txn_count=count, total_usd=paid, total_received_usd=received)
    return graph


def network_features(graph: nx.DiGraph) -> pd.DataFrame:
    """Compute topology on all observed nodes, including unlabeled neighbors."""
    component_sizes = {}
    for component in nx.weakly_connected_components(graph):
        component_sizes.update(dict.fromkeys(component, len(component)))
    rows = []
    for bank, account in graph:
        node = (bank, account)
        incoming, outgoing = set(graph.predecessors(node)), set(graph.successors(node))
        neighbors = incoming | outgoing
        total = len(incoming) + len(outgoing)
        rows.append((bank, account, len(incoming), len(outgoing), len(neighbors),
                     (len(outgoing) - len(incoming)) / total if total else 0.,
                     len(incoming & outgoing) / len(neighbors) if neighbors else 0.,
                     component_sizes[node]))
    return pd.DataFrame(rows, columns=["bank_id", "account_id"] + FEATURE_COLUMNS)


def join_network_features(table: pd.DataFrame, features: pd.DataFrame) -> pd.DataFrame:
    """Join existing labeled tables; reject ambiguous account-only join keys."""
    selected = features.loc[features.account_id.isin(table.account_id)]
    if selected.account_id.duplicated().any():
        raise ValueError("Ambiguous account numbers in labeled table")
    result = table.merge(selected.drop(columns="bank_id"), on="account_id",
                         how="left", validate="one_to_one")
    if result[FEATURE_COLUMNS].isna().any().any():
        raise ValueError("Labeled accounts without graph features")
    return result
