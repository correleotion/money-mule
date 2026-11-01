"""One-hop neighbor features from the cutoff-safe Account graph (experiment).

See docs/neighbor_features_design.md. Observation-window ledger only; no labels.
"""
import networkx as nx
import numpy as np
import pandas as pd

FEATURE_COLUMNS = ["recipient_forward_share", "sender_relay_share",
                   "nbr_mean_log_degree_out", "nbr_mean_log_degree_in", "nbr_sparse_share"]
SPARSE_MAX = 3


def _external_count(graph, node):
    return (sum(d["txn_count"] for _, _, d in graph.in_edges(node, data=True))
            + sum(d["txn_count"] for _, _, d in graph.out_edges(node, data=True)))


def _degree(graph, node):
    return len(set(graph.predecessors(node)) | set(graph.successors(node)))


def neighbor_features(graph: nx.DiGraph) -> pd.DataFrame:
    """Five one-hop columns for every node; NaN where the neighbor set is empty."""
    count = {n: _external_count(graph, n) for n in graph}
    degree = {n: _degree(graph, n) for n in graph}
    rows = []
    for node in graph:
        out_n, in_n = set(graph.successors(node)), set(graph.predecessors(node))
        forward = [any(x != node for x in graph.successors(r)) for r in out_n]
        relay = [any(x != node for x in graph.predecessors(s)) for s in in_n]
        everyone = out_n | in_n
        rows.append((
            node[0], node[1],
            np.mean(forward) if out_n else np.nan,
            np.mean(relay) if in_n else np.nan,
            np.mean([np.log1p(degree[r]) for r in out_n]) if out_n else np.nan,
            np.mean([np.log1p(degree[s]) for s in in_n]) if in_n else np.nan,
            np.mean([count[x] <= SPARSE_MAX for x in everyone]) if everyone else np.nan))
    return pd.DataFrame(rows, columns=["bank_id", "account_id"] + FEATURE_COLUMNS)
