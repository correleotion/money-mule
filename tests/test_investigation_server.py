import networkx as nx
import pandas as pd
import pytest

from src.visualization import investigation_server as server


def test_request_boundaries_do_not_load_data(monkeypatch):
    def refuse(*args):
        raise AssertionError('Invalid request must not load the ledger')
    monkeypatch.setattr(server, 'graph_payload', refuse)
    assert server.api_payload('/api/health', {}) == {'status': 'ok'}
    for params in [{'account':['../../etc/passwd']}, {'account':['ABC'],'limit':['31']},
                   {'account':['ABC'],'limit':['-1']}, {'account':['ABC'],'limit':['bad']}]:
        with pytest.raises(ValueError):
            server.api_payload('/api/graph', params)
    with pytest.raises(ValueError):
        server.api_payload('/api/queue', {'q':['A'*65]})
    with pytest.raises(KeyError):
        server.api_payload('/api/unknown', {})


def test_graph_serialization_has_typed_relations_and_no_future_transactions(monkeypatch):
    from src.visualization import dashboard_data as data
    columns=['Timestamp','From Bank','From Account','To Bank','To Account','Amount Received',
             'Receiving Currency','Amount Paid','Payment Currency','Payment Format']
    ledger=pd.DataFrame([
        ['2022-09-03','01','ABC','02','DEF',5.,'US Dollar',5.,'US Dollar','ACH'],
        ['2022-09-07','01','ABC','03','FFF',9.,'US Dollar',9.,'US Dollar','ACH']
    ],columns=columns)
    ledger['Timestamp']=pd.to_datetime(ledger.Timestamp)
    owners=pd.DataFrame([['1','ABC','E1'],['2','DEF','E2']],columns=['Bank ID','Account Number','Entity ID'])
    table=pd.DataFrame([dict(account_id='ABC',score=.12,rank=1),dict(account_id='DEF',score=.1,rank=2)])
    monkeypatch.setattr(server,'ledger',lambda:(ledger,pd.Series({'US Dollar':1.}),owners))
    monkeypatch.setattr(server,'queue',lambda:table)
    monkeypatch.setattr(data,'load_snapshot',lambda:{'observation_start':'2022-09-03','observation_end':'2022-09-06'})
    server.graph_payload.cache_clear()
    try:
        result=server.graph_payload('ABC',12)
        nodes=[e['data'] for e in result['elements'] if 'source' not in e['data']]
        edges=[e['data'] for e in result['elements'] if 'source' in e['data']]
        assert {n['kind'] for n in nodes} == {'Entity','Account','Bank'}
        assert {e['relation'] for e in edges} == {'OWNS','HELD_AT','TRANSFERRED_TO'}
        assert result['transaction_count']==1
        assert result['transactions'][0]['amount']==5
        assert all(n['label']!='FFF' for n in nodes)
        assert len({n['id'] for n in nodes})==len(nodes)
        assert not any('label' in n and isinstance(n['label'], int) for n in nodes)
    finally:
        server.graph_payload.cache_clear()


def test_offline_neo4j_returns_service_unavailable(monkeypatch):
    def offline(*args):
        raise ConnectionError('Neo4j is offline. Open Docker Desktop.')
    monkeypatch.setattr(server,'api_payload',offline)
    handler=object.__new__(server.Handler)
    handler.path='/api/kg-preview?dataset=HI-Small'
    responses=[]
    handler.reply=lambda *args:responses.append(args)
    handler.do_GET()
    assert responses[0][0]==503
    assert b'Open Docker Desktop' in responses[0][1]
