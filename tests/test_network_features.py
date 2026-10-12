import networkx as nx
import pandas as pd
import pytest

from src.features.network import build_account_graph, network_features, join_network_features

WINDOW = {"observation_start": "2022-09-01", "observation_end": "2022-09-04 23:59:59"}
RATES = pd.Series({"US Dollar": 1., "Euro": 2.})


def ledger():
    return pd.DataFrame([
        ["2022-09-01", "1", "A", "2", "B", 100, "US Dollar", 100, "US Dollar"],
        ["2022-09-02", "1", "A", "2", "B", 50, "US Dollar", 50, "US Dollar"],
        ["2022-09-02", "2", "B", "1", "A", 20, "Euro", 40, "US Dollar"],
        ["2022-09-03", "3", "C", "1", "A", 30, "US Dollar", 30, "US Dollar"],
        ["2022-09-04 23:59:59", "4", "D", "4", "D", 900, "US Dollar", 900, "US Dollar"],
        ["2022-09-05", "1", "A", "9", "FUTURE", 9999, "US Dollar", 9999, "US Dollar"],
        ["2022-08-31 23:59:59", "1", "A", "8", "PAST", 9999, "US Dollar", 9999, "US Dollar"],
    ], columns=["Timestamp", "From Bank", "From Account", "To Bank", "To Account",
                "Amount Received", "Receiving Currency", "Amount Paid", "Payment Currency"])


def test_graph_aggregation_cutoffs_and_features():
    transactions = ledger()
    transactions["Is Laundering"] = 1
    transactions["typology"] = "secret"
    graph = build_account_graph(transactions, WINDOW, RATES)
    assert nx.utils.graphs_equal(graph, build_account_graph(transactions.iloc[:5], WINDOW, RATES))
    assert graph.number_of_nodes() == 4
    assert graph.number_of_edges() == 3
    assert not list(nx.selfloop_edges(graph))
    assert graph[("1", "A")][("2", "B")] == {
        "txn_count": 2, "total_usd": 150., "total_received_usd": 150.}
    assert graph[("2", "B")][("1", "A")]["total_received_usd"] == 40
    assert all(not attributes for _, attributes in graph.nodes(data=True))
    features = network_features(graph).set_index("account_id")
    assert features.loc["A", "unique_inbound_counterparties"] == 2
    assert features.loc["A", "unique_outbound_counterparties"] == 1
    assert features.loc["A", "unique_all_counterparties"] == 2
    assert features.loc["A", "fan_imbalance"] == pytest.approx(-1/3)
    assert features.loc["A", "reciprocal_edge_share"] == .5
    assert features.loc["A", "component_size"] == 3
    assert features.loc["D", "component_size"] == 1
    assert features.loc["D", "reciprocal_edge_share"] == 0
    assert build_account_graph(transactions.iloc[:0], WINDOW, RATES).number_of_nodes() == 0


def test_bank_keys_and_ambiguous_join():
    transactions = ledger().iloc[[0]].copy()
    transactions["To Account"] = "A"
    graph = build_account_graph(transactions, WINDOW, RATES)
    assert graph.number_of_nodes() == 2
    assert graph.number_of_edges() == 1
    features = network_features(graph)
    with pytest.raises(ValueError, match="Ambiguous"):
        join_network_features(pd.DataFrame({"account_id": ["A"], "label": [1]}), features)


def test_join_preserves_unlabeled_neighbors_and_validation():
    features = network_features(build_account_graph(ledger(), WINDOW, RATES))
    table = pd.DataFrame({"account_id": ["A"], "label": [1], "inbound_total": [70.]})
    joined = join_network_features(table, features)
    assert len(joined) == 1
    assert joined.loc[0, "component_size"] == 3
    assert joined.loc[0, "label"] == 1
    with pytest.raises(ValueError, match="without graph"):
        join_network_features(pd.DataFrame({"account_id": ["UNKNOWN"]}), features)
    with pytest.raises(ValueError, match="No USD rate"):
        build_account_graph(ledger(), WINDOW, pd.Series({"US Dollar": 1.}))
    bad = ledger()
    bad.loc[0, "Amount Paid"] = -1
    with pytest.raises(ValueError, match="Invalid amounts"):
        build_account_graph(bad, WINDOW, RATES)
