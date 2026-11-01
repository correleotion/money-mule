import json

import pytest

from src.visualization import neo4j_service as service


def test_preview_uses_real_relationships_and_namespaces_kinds(tmp_path,monkeypatch):
    monkeypatch.setattr(service,'HOME',tmp_path)
    (tmp_path/'verified.json').write_text(json.dumps({'Account':2,'Entity':1,'Bank':1}))
    calls = []
    def query(statement,parameters):
        calls.append((statement,parameters))
        if 'RETURN a.bank' in statement:
            return [{'row':['1','ABC']}]
        if 'AS nodes' in statement:
            return [{'row':[[{'id':'same','kind':'Entity','label':'Owner','dataset':'HI-Small'},
                             {'id':'account','kind':'Account','label':'ABC','dataset':'HI-Small'},
                             {'id':'same','kind':'Bank','label':'1','dataset':'HI-Small'}],
                            [{'source':'same','target':'account','relation':'OWNS'},
                             {'source':'account','target':'same','relation':'HELD_AT'}]]}]
        return [{'row':['account','account',2,10]}]
    monkeypatch.setattr(service,'query',query)
    result = service.preview('HI-Small')
    nodes = [e['data'] for e in result['elements'] if 'kind' in e['data']]
    edges = [e['data'] for e in result['elements'] if 'source' in e['data']]
    assert len({n['id'] for n in nodes}) == 3
    ids = {n['id'] for n in nodes}
    assert all(e['source'] in ids and e['target'] in ids for e in edges)
    assert next(e for e in edges if e['relation']=='TRANSFERRED_TO')['txn_count'] == 2
    assert calls[0][1] == {'dataset':'HI-Small'}
    with pytest.raises(ValueError):
        service.preview("x' RETURN 1")


def test_offline_database_has_actionable_error_without_credentials(tmp_path,monkeypatch):
    import urllib.error
    monkeypatch.setattr(service,'HOME',tmp_path)
    (tmp_path/'connection.env').write_text('NEO4J_AUTH=neo4j/private-test-password\n')
    def offline(*args,**kwargs):
        raise urllib.error.URLError('Connection refused')
    monkeypatch.setattr(service.urllib.request,'urlopen',offline)
    with pytest.raises(ConnectionError,match='Open Docker Desktop') as error:
        service.query('RETURN 1')
    assert 'private-test-password' not in str(error.value)


def test_container_uses_private_database_url_and_env_credentials(monkeypatch):
    import io
    import base64
    monkeypatch.setenv('NEO4J_HTTP_URL','http://neo4j:7474/')
    monkeypatch.setenv('NEO4J_AUTH','neo4j/container-test-secret')
    def respond(request,timeout):
        assert request.full_url=='http://neo4j:7474/db/neo4j/tx/commit'
        assert request.get_header('Authorization')=='Basic '+base64.b64encode(b'neo4j:container-test-secret').decode()
        body=json.loads(request.data)
        assert body['statements'][0]['parameters']=={'dataset':'HI-Large'}
        return io.BytesIO(json.dumps({'errors':[],'results':[{'data':[]}]}).encode())
    monkeypatch.setattr(service.urllib.request,'urlopen',respond)
    assert service.query('RETURN $dataset',{'dataset':'HI-Large'})==[]


def test_preview_works_for_ownership_only_datasets(tmp_path, monkeypatch):
    monkeypatch.setattr(service, 'HOME', tmp_path)
    (tmp_path / 'verified.json').write_text(json.dumps({'Account': 1, 'Entity': 1, 'Bank': 1}))
    seeds = []

    def query(statement, parameters):
        if 'RETURN a.bank' in statement:
            seeds.append('TRANSFERRED_TO' in statement)
            return [] if 'TRANSFERRED_TO' in statement else [{'row': ['1', 'ABC']}]   # no transfers anywhere
        if 'AS nodes' in statement:
            return [{'row': [[{'id': 'e', 'kind': 'Entity', 'label': 'Owner', 'dataset': 'HI-Large'},
                              {'id': 'a', 'kind': 'Account', 'label': 'ABC', 'dataset': 'HI-Large'},
                              {'id': 'b', 'kind': 'Bank', 'label': '1', 'dataset': 'HI-Large'}],
                             [{'source': 'e', 'target': 'a', 'relation': 'OWNS'}, {'source': 'a', 'target': 'b', 'relation': 'HELD_AT'}]]}]
        return []
    monkeypatch.setattr(service, 'query', query)
    result = service.preview('HI-Large')
    assert seeds == [True, False]                                   # tried transfers first, then any account
    assert {e['data'].get('relation') for e in result['elements']} >= {'OWNS', 'HELD_AT'}
    assert result['seed'] == {'bank': '1', 'account': 'ABC'}

    monkeypatch.setattr(service, 'query', lambda *a: [])
    with pytest.raises(ValueError, match='not imported'):
        service.preview('HI-Large')
