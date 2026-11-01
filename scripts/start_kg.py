"""Build and start the local Neo4j KG. Never overwrites an existing graph."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import time
import urllib.error

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.visualization.neo4j_catalog import export_catalog
from src.visualization.system_catalog import DATABASE
from src.visualization.neo4j_service import query

HOME = ROOT / 'data/processed/neo4j'
IMAGE = 'neo4j:5.26-community@sha256:249a1ec6e3c52d82101a5ed33d6ed2b5ed5b0017b21a28c0bfebc335e87fb177'
# Defaults are the normal setup. The overrides let a second, isolated copy run next to an existing one (testing).
NAME = os.environ.get('KG_CONTAINER', 'money-mule-kg')
HTTP_PORT = os.environ.get('KG_HTTP_PORT', '7474')
BOLT_PORT = os.environ.get('KG_BOLT_PORT', '7687')


def run(*args):
    return subprocess.run(args, check=True)


def main():
    HOME.mkdir(parents=True, exist_ok=True)
    manifest_path = HOME/'import/manifest.json'
    if not manifest_path.exists():
        export_catalog(DATABASE, HOME/'import')
    manifest = json.loads(manifest_path.read_text())
    if 'source' in manifest and manifest['source'] != {'bytes':DATABASE.stat().st_size, 'mtime_ns':DATABASE.stat().st_mtime_ns}:
        raise RuntimeError('Catalog changed: inspect existing export/graph before rebuilding')
    connection = HOME/'connection.env'
    if not connection.exists():
        descriptor = os.open(connection, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            stream.write('NEO4J_AUTH=neo4j/'+secrets.token_urlsafe(24)+'\n')
    (HOME/'store-full').mkdir(exist_ok=True)
    if not (HOME/'imported.json').exists():
        if (HOME/'store-full/databases/neo4j').exists():
            raise RuntimeError('Incomplete existing Neo4j store: inspect before retrying import')
        run('docker','run','--rm','--memory=5g','--env','HEAP_SIZE=1G',
            '-v',str(HOME/'store-full')+':/data','-v',str(HOME/'import')+':/import:ro',IMAGE,
            'neo4j-admin','database','import','full','neo4j','--threads=4','--max-off-heap-memory=2G',
            '--strict=true','--bad-tolerance=0',
            '--nodes=Account=/import/accounts.csv','--nodes=Entity=/import/entities.csv',
            '--nodes=Bank=/import/banks.csv','--relationships=OWNS=/import/owns.csv',
            '--relationships=HELD_AT=/import/held_at.csv',
            '--relationships=TRANSFERRED_TO=/import/transfers.csv')
        (HOME/'imported.json').write_text(json.dumps(manifest))
    exists = subprocess.run(['docker','container','inspect',NAME], stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode == 0
    if exists:
        run('docker','start',NAME)
    else:
        run('docker','run','-d','--name',NAME,'--restart=unless-stopped','--memory=4g',
            '--publish',f'127.0.0.1:{HTTP_PORT}:7474','--publish',f'127.0.0.1:{BOLT_PORT}:7687',
            '--env-file',str(connection),'-e','NEO4J_server_memory_heap_initial__size=512m',
            '-e','NEO4J_server_memory_heap_max__size=1G','-e','NEO4J_server_memory_pagecache_size=1G',
            '-e','NEO4J_dbms_security_allow__csv__import__from__file__urls=false',
            '-e','NEO4J_dbms_usage__report_enabled=false',
            '-v',str(HOME/'store-full')+':/data',IMAGE)
    for attempt in range(90):
        try:
            query('RETURN 1')
            break
        except (OSError,urllib.error.URLError):
            time.sleep(2)
    else:
        raise RuntimeError('Neo4j did not become ready; inspect docker logs money-mule-kg')
    for label in ['Account','Entity','Bank']:
        query(f'CREATE CONSTRAINT {label.lower()}_uid IF NOT EXISTS FOR (n:{label}) REQUIRE n.uid IS UNIQUE')
    query('CREATE INDEX account_identity IF NOT EXISTS FOR (n:Account) ON (n.dataset,n.bank,n.account)')
    query('CREATE INDEX account_dataset IF NOT EXISTS FOR (n:Account) ON (n.dataset)')
    query('CALL db.awaitIndexes(300)')
    checks = {}
    for label, file in [('Account','accounts.csv'),('Entity','entities.csv'),('Bank','banks.csv')]:
        count = query(f'MATCH (n:{label}) RETURN count(n)')[0]['row'][0]
        if count != manifest['counts'][file]:
            raise RuntimeError(f'{label}: expected {manifest["counts"][file]}, got {count}')
        checks[label] = count
    for relation, file in [('OWNS','owns.csv'),('HELD_AT','held_at.csv'),('TRANSFERRED_TO','transfers.csv')]:
        count = query(f'MATCH ()-[r:{relation}]->() RETURN count(r)')[0]['row'][0]
        if count != manifest['counts'][file]:
            raise RuntimeError(f'{relation}: expected {manifest["counts"][file]}, got {count}')
        checks[relation] = count
    (HOME/'verified.json').write_text(json.dumps(checks,indent=2))
    print(json.dumps(checks,indent=2))
    print(f'KG ready: http://127.0.0.1:{HTTP_PORT}/browser/ ; local credentials: data/processed/neo4j/connection.env')


if __name__ == '__main__':
    main()
