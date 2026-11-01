import networkx as nx
import numpy as np

from src.features.neighbor import FEATURE_COLUMNS, neighbor_features


def _g():
    g = nx.DiGraph()
    for a, b, n in [("S", "V", 1), ("V", "R1", 1), ("V", "R2", 1), ("R1", "X", 5), ("P", "S", 1)]:
        g.add_edge(("1", a), ("1", b), txn_count=n)
    return g


def _row(f, name):
    return f[f.account_id == name].iloc[0]


def test_toy_graph_values():
    f = neighbor_features(_g())
    v = _row(f, "V")
    assert v.recipient_forward_share == 0.5      # R1 forwards to X, R2 does not
    assert v.sender_relay_share == 1.0           # S received from P
    assert np.isclose(v.nbr_mean_log_degree_out, np.mean([np.log1p(2), np.log1p(1)]))
    assert np.isclose(v.nbr_mean_log_degree_in, np.log1p(2))
    assert np.isclose(v.nbr_sparse_share, 2 / 3)  # R1 has 6 txns, S 2, R2 1


def test_missing_when_no_neighbors_of_kind_and_self_excluded():
    g = nx.DiGraph()
    g.add_edge(("1", "A"), ("1", "B"), txn_count=1)
    g.add_edge(("1", "B"), ("1", "A"), txn_count=1)  # reciprocal edge must not count as forwarding
    f = neighbor_features(g)
    assert _row(f, "A").recipient_forward_share == 0.0
    h = nx.DiGraph()
    h.add_edge(("1", "A"), ("1", "B"), txn_count=1)
    r = _row(neighbor_features(h), "B")
    assert np.isnan(r.recipient_forward_share) and np.isnan(r.nbr_mean_log_degree_out)
    assert list(neighbor_features(h).columns[2:]) == FEATURE_COLUMNS
