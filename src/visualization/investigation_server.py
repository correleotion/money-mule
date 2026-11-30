"""Read-only local React workspace: python -m src.visualization.investigation_server."""
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import re
from threading import Lock
from urllib.parse import parse_qs, urlparse

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DIST = ROOT / 'app/web/dist'
LOAD_LOCK = Lock()


@lru_cache(maxsize=1)
def queue():
    from src.visualization.dashboard_data import alert_queue
    return alert_queue()


@lru_cache(maxsize=1)
def ledger():
    from src.visualization.dashboard_data import load_transactions, frozen_rates
    data = load_transactions()
    owners = pd.read_csv(ROOT / 'data/raw/HI-Small_accounts.csv', dtype=str)
    return data, frozen_rates(data), owners


def queue_payload(query=''):
    from src.visualization.dashboard_data import load_snapshot
    table = queue()
    selected = table.loc[table.account_id.str.contains(query, case=False, regex=False)].head(60)
    columns = ['account_id', 'rank', 'score', 'inbound_txn_count', 'outbound_txn_count']
    return dict(accounts=json.loads(selected[columns].to_json(orient='records')),
                total=len(table), matches=int(table.account_id.str.contains(query, case=False, regex=False).sum()),
                snapshot=load_snapshot(), dataset='HI-Small', split='Validation')


@lru_cache(maxsize=24)
def graph_payload(account, limit):
    from src.visualization.dashboard_data import ego_graph, account_window, load_snapshot
    from src.visualization.knowledge_graph import build_knowledge_graph
    # Avoid concurrent duplicate cold loads of the multi-million-row ledger.
    with LOAD_LOCK:
        transactions, rates, owners = ledger()
    snapshot = load_snapshot()
    graph, focal = ego_graph(transactions, account, snapshot, rates)
    kg = build_knowledge_graph(graph, focal, owners, limit)
    ranked = queue().set_index('account_id')
    elements = []
    def node_id(node):
        return json.dumps(node, separators=(',', ':'))
    for node, attrs in kg.nodes(data=True):
        data = dict(id=node_id(node), **attrs)
        if attrs['kind'] == 'Account':
            match = ranked.loc[attrs['label']] if attrs['label'] in ranked.index else None
            data.update(score=float(match.score) if match is not None else None,
                        rank=int(match['rank']) if match is not None else None)
        elements.append(dict(data=data))
    for index, (a, b, attrs) in enumerate(kg.edges(data=True)):
        label = attrs['relation']
        if label == 'TRANSFERRED_TO':
            label = f"{attrs['txn_count']} tx · ${attrs['total_usd']:,.0f}"
        elements.append(dict(data=dict(id=f'edge-{index}', source=node_id(a), target=node_id(b),
                                       label=label, **attrs)))
    own = account_window(transactions, account, snapshot)
    rows = []
    for _, row in own.sort_values('Timestamp', ascending=False).head(100).iterrows():
        outgoing = str(row['From Account']) == account and str(row['From Bank']) == focal[0]
        rows.append(dict(timestamp=str(row.Timestamp), sender=str(row['From Account']),
                         receiver=str(row['To Account']), direction='out' if outgoing else 'in',
                         amount=float(row['Amount Paid']), currency=str(row['Payment Currency']),
                         format=str(row['Payment Format'])))
    return dict(elements=elements, coverage=kg.graph, account=account,
                transactions=rows, transaction_count=len(own), dataset='HI-Small', split='Validation')


def api_payload(path, params):
    if path == '/api/kg-preview':
        dataset = params.get('dataset', ['HI-Small'])[0]
        try:   # Neo4j when it is running; otherwise the same preview from the local catalog (demo bundle)
            from src.visualization.neo4j_service import preview
            return dict(preview(dataset), source='neo4j')
        except (ConnectionError, FileNotFoundError, ImportError, OSError):
            from src.visualization.system_catalog import catalog_preview
            return catalog_preview(dataset)
    if path == '/api/health':
        return {'status': 'ok'}
    if path in ['/api/catalog', '/api/nodes', '/api/network', '/api/node-at', '/api/bank-flows'] or (path == '/api/queue' and 'dataset' in params):
        from src.visualization.system_catalog import bank_flows, catalog, node_rows, system_network, node_at
        if path == '/api/catalog':
            return catalog()
        dataset = params.get('dataset', ['HI-Small'])[0]
        if path == '/api/node-at':
            return node_at(dataset, params.get('kind', ['Account'])[0], int(params.get('ordinal', ['0'])[0]))
        if path == '/api/network':
            return system_network(dataset, params.get('account', [''])[0], params.get('bank', [''])[0], int(params.get('limit', ['12'])[0]))
        if path == '/api/bank-flows':
            return bank_flows(dataset, int(params.get('limit', ['20'])[0]))
        return node_rows(dataset, params.get('kind', ['Account'])[0], params.get('q', [''])[0],
                         params.get('bank', [''])[0], int(params.get('offset', ['0'])[0]), int(params.get('limit', ['40'])[0]), params.get('entity', [''])[0])
    if path == '/api/queue':
        query = params.get('q', [''])[0].strip()
        if len(query) > 64:
            raise ValueError('Search must be at most 64 characters')
        return queue_payload(query)
    if path == '/api/graph':
        account = params.get('account', [''])[0].strip().upper()
        if not re.fullmatch(r'[0-9A-F]{1,32}', account):
            raise ValueError('Invalid account ID')
        limit = int(params.get('limit', ['12'])[0])
        if not 3 <= limit <= 30:
            raise ValueError('Account limit must be between 3 and 30')
        return graph_payload(account, limit)
    raise KeyError('API endpoint not found')


# mimetypes reads the Windows registry, where .js can be mapped to text/plain; browsers then refuse to run
# <script type="module">. Fixed types for everything the built frontend uses.
CONTENT_TYPES = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css',
                 '.json': 'application/json', '.svg': 'image/svg+xml', '.png': 'image/png', '.ico': 'image/x-icon',
                 '.woff': 'font/woff', '.woff2': 'font/woff2', '.map': 'application/json'}


def content_type_for(path):
    return CONTENT_TYPES.get(Path(path).suffix.lower()) or mimetypes.guess_type(path)[0] or 'application/octet-stream'


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == '/api/layout':
            try:
                from src.visualization.system_catalog import bank_layout_bytes
                dataset = parse_qs(url.query).get('dataset', ['HI-Small'])[0]
                self.reply(200, bank_layout_bytes(dataset), 'application/octet-stream')
            except ValueError as error:
                self.reply(400, json.dumps({'error': str(error)}).encode(), 'application/json')
            except FileNotFoundError:
                self.reply(503, b'{"error":"Local dataset artifacts are missing; see README."}', 'application/json')
            except Exception:
                self.log_error('Layout request failed')
                self.reply(500, b'{"error":"Unable to build the node layout."}', 'application/json')
            return
        if url.path.startswith('/api/'):
            try:
                payload = api_payload(url.path, parse_qs(url.query))
                self.reply(200, json.dumps(payload, allow_nan=False).encode(), 'application/json')
            except (ValueError, KeyError) as error:
                self.reply(400 if isinstance(error, ValueError) else 404,
                           json.dumps({'error': str(error)}).encode(), 'application/json')
            except ConnectionError as error:
                self.reply(503, json.dumps({'error': str(error)}).encode(), 'application/json')
            except FileNotFoundError:
                self.reply(503, b'{"error":"Local dataset artifacts are missing; see README."}', 'application/json')
            except Exception:
                self.log_error('API request failed')
                self.reply(500, b'{"error":"Unable to load the local investigation data."}', 'application/json')
            return
        path = (DIST / url.path.lstrip('/')).resolve()
        if not path.is_relative_to(DIST.resolve()):
            self.reply(403, b'Forbidden', 'text/plain')
            return
        if not path.is_file():
            path = DIST / 'index.html'
        if not path.exists():
            self.reply(503, b'Build the frontend: cd app/web && npm install && npm run build', 'text/plain')
            return
        self.reply(200, path.read_bytes(), content_type_for(path))

    def reply(self, status, body, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass


if __name__ == '__main__':
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(os.environ.get('PORT', '8765'))
    print(f'Trace workspace: http://{host}:{port}', flush=True)
    ThreadingHTTPServer((host, port), Handler).serve_forever()
