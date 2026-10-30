import networkx as nx
import pandas as pd
import pytest

from src.visualization.knowledge_graph import build_knowledge_graph, graph_html


def test_typed_relations_identity_and_display_limit():
    graph = nx.DiGraph(observation_start='2022-09-03', observation_end='2022-09-06')
    graph.add_edge(('010', 'A'), ('020', 'B'), txn_count=2, total_usd=100)
    graph.add_edge(('030', 'B'), ('010', 'A'), txn_count=1, total_usd=20)
    owners = pd.DataFrame([
        ['10', 'A', 'E1'], ['20', 'B', 'E2'], ['30', 'B', 'E3'], ['40', 'FUTURE', 'E4']
    ], columns=['Bank ID', 'Account Number', 'Entity ID'])
    original = graph.copy()
    kg = build_knowledge_graph(graph, ('010', 'A'), owners, 2)
    assert kg.graph['omitted_accounts'] == 1
    assert ('Account', '20', 'B') in kg and ('Account', '30', 'B') not in kg
    assert ('Entity', 'E4') not in kg
    assert {a['relation'] for *_, a in kg.edges(data=True)} == {'OWNS', 'HELD_AT', 'TRANSFERRED_TO'}
    assert kg.nodes[('Account', '10', 'A')]['focal']
    transfer = [a for *_, a in kg.edges(data=True) if a['relation'] == 'TRANSFERRED_TO'][0]
    assert transfer['total_usd'] == 100 and transfer['txn_count'] == 2
    assert nx.utils.graphs_equal(graph, original)
    full = build_knowledge_graph(graph, ('010', 'A'), owners, 3)
    assert ('Account', '30', 'B') in full
    assert full.number_of_edges() == 8
    with pytest.raises(ValueError, match='without owner'):
        build_knowledge_graph(graph, ('010', 'A'), owners.iloc[:1])


def test_html_escapes_untrusted_source_identifiers():
    graph = nx.DiGraph()
    graph.add_node(('1', '</script><img src=x>'))
    owners = pd.DataFrame([['1', '</script><img src=x>', 'E']],
                          columns=['Bank ID', 'Account Number', 'Entity ID'])
    html = graph_html(build_knowledge_graph(graph, ('1', '</script><img src=x>'), owners))
    assert '<img src=x>' not in html
    assert 'aria-label=' in html and 'HELD_AT' in html
    assert '\\u003c/script>' in html
