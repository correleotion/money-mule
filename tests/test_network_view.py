import networkx as nx
import pytest

from src.visualization.network_view import render_ego_graph


def test_render_real_graph_shape(tmp_path):
    graph = nx.DiGraph(observation_start="2022-09-01", observation_end="2022-09-04")
    graph.add_edge(("1", "A"), ("2", "B"), txn_count=2, total_usd=150.)
    original = graph.copy()
    output = render_ego_graph(graph, ("1", "A"), tmp_path / "graph.png")
    assert output.read_bytes().startswith(b"\x89PNG")
    assert nx.utils.graphs_equal(graph, original)
    with pytest.raises(ValueError, match="Account not in graph"):
        render_ego_graph(graph, ("9", "missing"), tmp_path / "missing.png")
