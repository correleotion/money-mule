"""Read-only queries for the local Neo4j investigation viewer."""
import base64
import json
import os
import urllib.request
import urllib.error

from src.visualization.system_catalog import ROOT, VARIANTS

HOME = ROOT/'data/processed/neo4j'


def query(statement, parameters=None):
    auth = os.environ.get('NEO4J_AUTH') or (HOME/'connection.env').read_text().strip().split('=',1)[1]
    auth = auth.replace('/',':',1)
    request = urllib.request.Request(os.environ.get('NEO4J_HTTP_URL', 'http://127.0.0.1:7474').rstrip('/')+'/db/neo4j/tx/commit',
        data=json.dumps({'statements':[{'statement':statement,'parameters':parameters or {}}]}).encode(),
        headers={'Content-Type':'application/json','Authorization':'Basic '+base64.b64encode(auth.encode()).decode()})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            result = json.load(response)
    except urllib.error.HTTPError as error:
        raise ConnectionError('Neo4j rejected the connection; check the local database credentials and service logs.') from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise ConnectionError('Neo4j is offline or not ready. Open Docker Desktop, then run `python scripts/start_kg.py` (or `python scripts/run_demo.py --neo4j`) and reload the graph.') from error
    if result['errors']:
        raise RuntimeError('Neo4j graph query failed')
    return result['results'][0]['data']


def preview(dataset):
    if dataset not in VARIANTS:
        raise ValueError('Unknown dataset')
    manifest = json.loads((HOME/'verified.json').read_text())
    seed = query('MATCH (a:Account {dataset:$dataset})-[:TRANSFERRED_TO]->() RETURN a.bank, a.account LIMIT 1', {'dataset':dataset})
    if not seed:   # ownership-only dataset (e.g. HI-Large in the demo bundle): any imported account will do
        seed = query('MATCH (a:Account {dataset:$dataset}) RETURN a.bank, a.account LIMIT 1', {'dataset':dataset})
    if not seed:
        raise ValueError('Dataset is not imported')
    bank, account = seed[0]['row']
    records = query('''MATCH (a:Account {dataset:$dataset, bank:$bank, account:$account})
        OPTIONAL MATCH (a)-[t:TRANSFERRED_TO]-(b:Account)
        WITH a, collect(DISTINCT b)[..20] AS neighbors
        UNWIND [a]+neighbors AS n
        MATCH p=(e:Entity)-[:OWNS]->(n)-[:HELD_AT]->(bank:Bank)
        RETURN [x IN nodes(p) | {id:x.uid,kind:labels(x)[0],label:coalesce(x.account,x.entity,x.bank),dataset:x.dataset}] AS nodes,
               [r IN relationships(p) | {source:startNode(r).uid,target:endNode(r).uid,relation:type(r)}] AS edges''',
        {'dataset':dataset,'bank':bank,'account':account})
    nodes, edges = {}, {}
    for record in records:
        for node in record['row'][0]:
            # IDs must include kind: a bank ID and entity ID may coincide.
            nodes[(node['kind'],node['id'])] = node
        for edge in record['row'][1]:
            source_kind, target_kind = ('Entity','Account') if edge['relation']=='OWNS' else ('Account','Bank')
            edge = dict(edge,source=source_kind+':'+edge['source'],target=target_kind+':'+edge['target'])
            edges[(edge['source'],edge['target'],edge['relation'])] = edge
    accounts = [node['id'] for (kind,_),node in nodes.items() if kind=='Account']
    transfers = query('''MATCH (a:Account)-[r:TRANSFERRED_TO]->(b:Account)
        WHERE a.uid IN $ids AND b.uid IN $ids
        RETURN a.uid,b.uid,count(r),sum(r.usd)''', {'ids':accounts})
    for record in transfers:
        source,target,count,usd = record['row']
        edges[(source,target,'TRANSFERRED_TO')] = dict(source='Account:'+source,target='Account:'+target,relation='TRANSFERRED_TO',txn_count=count,usd=usd)
    elements = [{'data':dict(node,id=kind+':'+uid)} for (kind,uid),node in nodes.items()]
    elements += [{'data':dict(edge,id='kg-edge-'+str(index),label=edge['relation'])} for index,edge in enumerate(edges.values())]
    return dict(elements=elements,counts=manifest,dataset=dataset,seed=dict(bank=bank,account=account),
                browser_url=os.environ.get('NEO4J_BROWSER_URL', 'http://127.0.0.1:7474/browser/') or None,
                scope='Actual Neo4j relationships; preview up to 20 adjacent accounts. Complete graph remains queryable in Neo4j Browser.')
