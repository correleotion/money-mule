"""Run inside the deployed web container after the first Neo4j startup."""
import json
from src.visualization.neo4j_service import HOME, query

for label in ['Account','Entity','Bank']:
    query(f'CREATE CONSTRAINT {label.lower()}_uid IF NOT EXISTS FOR (n:{label}) REQUIRE n.uid IS UNIQUE')
query('CREATE INDEX account_identity IF NOT EXISTS FOR (n:Account) ON (n.dataset,n.bank,n.account)')
query('CREATE INDEX account_dataset IF NOT EXISTS FOR (n:Account) ON (n.dataset)')
query('CALL db.awaitIndexes(300)')
expected=json.loads((HOME/'verified.json').read_text())
for label in ['Account','Entity','Bank']:
    actual=query(f'MATCH (n:{label}) RETURN count(n)')[0]['row'][0]
    if actual!=expected[label]:
        raise RuntimeError(f'{label}: expected {expected[label]}, got {actual}')
for relation in ['OWNS','HELD_AT','TRANSFERRED_TO']:
    actual=query(f'MATCH ()-[r:{relation}]->() RETURN count(r)')[0]['row'][0]
    if actual!=expected[relation]:
        raise RuntimeError(f'{relation}: expected {expected[relation]}, got {actual}')
print('All Neo4j counts and indexes verified:',json.dumps(expected))
