"""Typed local KG from observed transfers and source ownership, without label inputs."""
from html import escape
import json

import networkx as nx

from src.features.kg import load_ownership


def build_knowledge_graph(graph, focal, accounts, limit=12):
    """Keep the focal account and strongest direct counterparties by paid USD."""
    if focal not in graph:
        raise ValueError('Account not observed in this window')
    if not 1 <= limit <= 30:
        raise ValueError('Account limit must be between 1 and 30')
    neighbors = (set(graph.predecessors(focal)) | set(graph.successors(focal))) - {focal}
    def volume(node):
        return sum(graph.get_edge_data(a, b, {}).get('total_usd', 0)
                   for a, b in [(node, focal), (focal, node)])
    selected = [focal] + sorted(neighbors, key=lambda n: (-volume(n), n))[:limit - 1]
    ownership = load_ownership(accounts)
    source = accounts.copy()
    source['Bank ID'] = source['Bank ID'].astype(str).str.lstrip('0')
    source = source.set_index(['Bank ID', 'Account Number'])
    kg = nx.MultiDiGraph(**graph.graph)
    kg.graph.update(available_accounts=len(neighbors) + 1,
                    displayed_accounts=len(selected), omitted_accounts=len(neighbors) + 1 - len(selected))
    for bank, account in selected:
        key = (str(bank).lstrip('0'), account)
        entity = ownership.get(key)
        if entity is None:
            raise ValueError(f'Observed account without owner: {key}')
        record = source.loc[key]
        a, e, b = ('Account', *key), ('Entity', entity), ('Bank', key[0])
        kg.add_node(a, kind='Account', label=account, bank=key[0], focal=(bank, account) == focal)
        kg.add_node(e, kind='Entity', label=entity, name=str(record.get('Entity Name', entity)))
        kg.add_node(b, kind='Bank', label=key[0], name=str(record.get('Bank Name', key[0])))
        kg.add_edge(e, a, relation='OWNS')
        kg.add_edge(a, b, relation='HELD_AT')
    for sender, receiver, attrs in graph.subgraph(selected).edges(data=True):
        a = ('Account', sender[0].lstrip('0'), sender[1])
        b = ('Account', receiver[0].lstrip('0'), receiver[1])
        kg.add_edge(a, b, relation='TRANSFERRED_TO', txn_count=int(attrs['txn_count']),
                    total_usd=float(attrs['total_usd']))
    return kg


def graph_html(kg):
    """Offline SVG with zoom, node selection and accessible text details."""
    lanes = {'Entity': 180, 'Account': 600, 'Bank': 1040}
    positions = {}
    account_nodes = [n for n, a in kg.nodes(data=True) if a['kind'] == 'Account']
    height = max(500, 160 * len(account_nodes) + 110)
    for kind, x in lanes.items():
        nodes = [n for n, a in kg.nodes(data=True) if a['kind'] == kind]
        for index, node in enumerate(nodes):
            positions[node] = (x, 110 + index * (height - 180) / max(1, len(nodes) - 1))
    svg = [f'<svg id="kg" viewBox="0 0 1260 {height}" role="img" aria-label="Entity Account Bank knowledge graph">',
           '<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="#64748b"/></marker></defs>']
    colors = {'Entity': '#7c3aed', 'Account': '#2563eb', 'Bank': '#059669'}
    for kind, x in lanes.items():
        svg.append(f'<text x="{x}" y="32" text-anchor="middle" fill="{colors[kind]}" font-size="20" font-weight="700">{kind}</text>')
    for a, b, attrs in kg.edges(data=True):
        x1, y1 = positions[a]; x2, y2 = positions[b]
        relation = attrs['relation']
        if relation == 'TRANSFERRED_TO':
            offset = 95 + abs(y2 - y1) * .15
            x1 += 76; x2 += 76
            path = f'M{x1},{y1} C{x1+offset},{y1} {x2+offset},{y2} {x2},{y2}'
            tx, ty = x1 + offset * .75, (y1 + y2) / 2
            label = f'TRANSFERRED_TO · {attrs["txn_count"]} tx · ${attrs["total_usd"]:,.2f}'
            color, dash = '#d97706', ''
        else:
            x1 += 90; x2 -= 90
            path = f'M{x1},{y1} L{x2},{y2}'
            tx, ty = (x1 + x2) / 2, (y1 + y2) / 2 - 8
            label = relation
            color, dash = '#94a3b8', 'stroke-dasharray="5 4"'
        svg.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2" {dash} marker-end="url(#arrow)"><title>{escape(label)}</title></path>')
        svg.append(f'<text x="{tx}" y="{ty}" text-anchor="middle" font-size="11" fill="{color}" paint-order="stroke" stroke="white" stroke-width="4">{escape(label)}</text>')
    details = []
    for index, (node, attrs) in enumerate(kg.nodes(data=True)):
        x, y = positions[node]; color = colors[attrs['kind']]
        details.append(dict(type=attrs['kind'], id=attrs['label'], **{k:v for k,v in attrs.items() if k not in ['kind','label']}))
        svg.append(f'<g class="node" tabindex="0" role="button" aria-label="{escape(attrs["kind"] + " " + attrs["label"], quote=True)}" data-index="{index}" transform="translate({x},{y})">')
        stroke = '#0f172a' if attrs.get('focal') else color
        if attrs['kind'] == 'Account':
            svg.append(f'<ellipse rx="85" ry="39" fill="#eff6ff" stroke="{stroke}" stroke-width="{4 if attrs.get("focal") else 2}"/>')
        else:
            svg.append(f'<rect x="-88" y="-39" width="176" height="78" rx="{8 if attrs["kind"] == "Bank" else 28}" fill="{color}15" stroke="{color}" stroke-width="2"/>')
        svg.append(f'<text text-anchor="middle" y="-7" fill="{color}" font-size="12">{attrs["kind"]}{" · FOCAL" if attrs.get("focal") else ""}</text><text text-anchor="middle" y="14" fill="#172b4d" font-size="14" font-weight="600">{escape(attrs["label"])}</text></g>')
    svg.append('</svg>')
    payload = json.dumps(details, ensure_ascii=True).replace('<', '\\u003c')
    return '''<!doctype html><html><meta charset="utf-8"><style>
    body{font:14px system-ui;color:#172b4d;margin:0;background:#fff}button{padding:8px 14px;border:1px solid #cbd5e1;border-radius:8px;background:white;cursor:pointer}
    .toolbar{display:flex;gap:8px;padding:12px;align-items:center;position:sticky;top:0;background:white;z-index:2}
    .node{cursor:pointer}.node:focus{outline:3px solid #f59e0b}.canvas{height:560px;overflow:auto;border:1px solid #dbe3ef;border-radius:12px}svg{width:100%;min-width:1000px}#detail{white-space:pre-wrap;padding:12px;background:#f1f5f9;border-radius:8px;min-height:55px}
    </style><div class="toolbar"><button id="in" aria-label="Zoom in">＋</button><button id="out" aria-label="Zoom out">−</button><button id="reset">Reset</button><span>คลิกโหนดเพื่อดูรายละเอียด · เลื่อนเพื่อดูกราฟ · ขอบเข้ม = บัญชีที่เลือก</span></div>
    <div class="canvas">''' + ''.join(svg) + '''</div><pre id="detail">เลือก Entity, Account หรือ Bank เพื่อดูข้อมูลจากแหล่งข้อมูล</pre>
    <script>(()=>{const details=''' + payload + ''';const graphSvg=document.getElementById('kg');let graphScale=1;
    function setGraphZoom(v){graphScale=Math.max(.5,Math.min(3,v));graphSvg.style.width=(graphScale*100)+'%';document.getElementById('reset').textContent='Reset · '+Math.round(graphScale*100)+'%';}
    document.getElementById('in').onclick=()=>setGraphZoom(graphScale+.25);document.getElementById('out').onclick=()=>setGraphZoom(graphScale-.25);document.getElementById('reset').onclick=()=>setGraphZoom(1);
    document.querySelectorAll('.node').forEach(n=>{const show=()=>{document.getElementById('detail').textContent=Object.entries(details[Number(n.dataset.index)]).map(([k,v])=>k+': '+v).join(' | ');};n.onclick=show;n.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();show();}};});})();</script></html>'''
