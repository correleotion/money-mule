"""Disk-backed inventory of all source nodes, plus explicitly bounded observation transfers."""
import argparse
from functools import lru_cache
import json
from pathlib import Path
import sqlite3

import networkx as nx
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
DATABASE = ROOT / 'data/processed/investigation_catalog/catalog.sqlite'
VARIANTS = ['HI-Small', 'LI-Small', 'HI-Medium', 'LI-Medium', 'HI-Large', 'LI-Large']
SMALL_WINDOW = {'observation_start':'2022-09-03 00:00:00', 'observation_end':'2022-09-06 23:59:59'}


def read_only_uri(path):
    """SQLite URI for a read-only open. Path.as_uri() percent-encodes spaces, '%', '#', '?' and writes Windows
    drives as file:///C:/..., which a hand-built 'file:C:\\...' string does not do reliably."""
    return Path(path).resolve().as_uri() + '?mode=ro'


def connect(path=None):
    if not Path(path or DATABASE).exists():
        raise FileNotFoundError('System catalog index is not built yet')
    db = sqlite3.connect(read_only_uri(path or DATABASE), uri=True)
    db.row_factory = sqlite3.Row
    return db


def configuration(dataset):
    if dataset == 'HI-Large':
        config = yaml.safe_load((ROOT/'configs/hi_large_experiment.yml').read_text())
        return config['snapshots']['validation'], 'August validation'
    return dict(SMALL_WINDOW), 'September observation'


def schema(db):
    db.executescript('''
    CREATE TABLE accounts(dataset TEXT, bank TEXT, account TEXT, entity TEXT, score REAL, rank INTEGER,
      PRIMARY KEY(dataset,bank,account)) WITHOUT ROWID;
    CREATE TABLE entities(dataset TEXT, entity TEXT, name TEXT, PRIMARY KEY(dataset,entity)) WITHOUT ROWID;
    CREATE TABLE banks(dataset TEXT, bank TEXT, name TEXT, accounts INTEGER DEFAULT 0, entities INTEGER DEFAULT 0,
      PRIMARY KEY(dataset,bank)) WITHOUT ROWID;
    CREATE TABLE metadata(dataset TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE transfers(dataset TEXT, timestamp TEXT, fb TEXT, fa TEXT, tb TEXT, ta TEXT,
      amount REAL, currency TEXT, format TEXT, usd REAL);
    ''')


def import_owners(db, dataset, path):
    for frame in pd.read_csv(path, dtype=str, chunksize=100000):
        if frame[['Bank ID','Account Number','Entity ID']].isna().any().any():
            raise ValueError(f'Missing identity in {dataset} ownership')
        frame['Bank ID'] = frame['Bank ID'].str.lstrip('0').replace('', '0')
        db.executemany('INSERT INTO accounts(dataset,bank,account,entity) VALUES(?,?,?,?)',
                       ((dataset,b,a,e) for b,a,e in frame[['Bank ID','Account Number','Entity ID']].itertuples(index=False,name=None)))
        entities = frame[['Entity ID','Entity Name']].drop_duplicates('Entity ID')
        banks = frame[['Bank ID','Bank Name']].drop_duplicates('Bank ID')
        db.executemany('INSERT OR IGNORE INTO entities VALUES(?,?,?)', ((dataset,e,n) for e,n in entities.itertuples(index=False,name=None)))
        db.executemany('INSERT OR IGNORE INTO banks(dataset,bank,name) VALUES(?,?,?)', ((dataset,b,n) for b,n in banks.itertuples(index=False,name=None)))
    db.commit()


def import_scores(db, dataset):
    if dataset == 'HI-Small':
        from src.visualization.dashboard_data import alert_queue
        table = alert_queue()
        rows = ((float(s),int(r),dataset,a) for a,s,r in table[['account_id','score','rank']].itertuples(index=False,name=None))
        model = 'E3 RF + SMOTE · saved Small validation scores'
    elif dataset == 'HI-Large':
        path=ROOT/'data/processed/hi_large_experiment/validation_scores.npz'
        if not path.exists():
            return None
        with np.load(path,allow_pickle=False) as values:
            table=pd.DataFrame({'account_id':values['account_ids'],'score':values['seed_mean']})
        table['rank']=table.score.rank(ascending=False,method='min').astype(int)
        rows=((float(s),int(r),dataset,a) for a,s,r in table[['account_id','score','rank']].itertuples(index=False,name=None))
        model = 'E3 RF + SMOTE · saved Large AUGUST validation scores'
    else:
        return None
    # Scores originally exclude ambiguous account numbers; retain that boundary.
    db.executemany('UPDATE accounts INDEXED BY account_lookup SET score=?,rank=? WHERE dataset=? AND account=?', rows)
    db.commit()
    return model


def transaction_frames(dataset):
    if dataset == 'HI-Large':
        from src.models.hi_large_experiment import bucket
        work=ROOT/'data/interim/hi_large_experiment'
        prepared=json.loads((work/'prepared.json').read_text())
        settings=prepared['preparation_config']
        wanted=yaml.safe_load((ROOT/'configs/hi_large_experiment.yml').read_text())
        if any(settings[key]!=wanted[key] for key in ['dataset','snapshots','partitions','transaction_bytes']):
            raise ValueError('Large prepared partitions do not match frozen August design')
        for index in range(settings['partitions']):
            for frame in pd.read_csv(work/f'part_{index:02d}.csv.gz',dtype={'From Bank':str,'From Account':str,'To Bank':str,'To Account':str},chunksize=100000):
                # Each row is stored in sender and receiver buckets; take sender's once.
                yield frame.loc[bucket(frame['From Account'],settings['partitions'])==index]
    else:
        columns=['Timestamp','From Bank','From Account','To Bank','To Account','Amount Received',
                 'Receiving Currency','Amount Paid','Payment Currency','Payment Format','Is Laundering']
        for frame in pd.read_csv(ROOT/f'data/raw/{dataset}_Trans.csv',dtype=str,chunksize=150000):
            frame.columns=columns
            frame['Timestamp']=pd.to_datetime(frame.Timestamp,format='mixed',errors='raise').dt.strftime('%Y-%m-%d %H:%M:%S')
            yield frame.drop(columns='Is Laundering')


def import_transfers(db,dataset):
    window,_=configuration(dataset)
    if dataset=='HI-Large':
        rates=pd.read_csv(ROOT/'data/processed/hi_large_experiment/train_fx_rates.csv',index_col=0).iloc[:,0]
    else:
        from src.data.currency import usd_rates
        # FX is derived from train-period rows only, including LI-Small's own source.
        frames=[]
        for frame in transaction_frames(dataset):
            selected=frame.loc[frame.Timestamp.le('2022-09-04 23:59:59') & frame['Payment Currency'].ne(frame['Receiving Currency'])]
            frames.append(selected)
        rates=usd_rates(pd.concat(frames,ignore_index=True),until='2022-09-04 23:59:59')
    total=0
    for frame in transaction_frames(dataset):
        frame=frame.loc[frame.Timestamp.between(window['observation_start'],window['observation_end'])].copy()
        if frame.empty:
            continue
        for column in ['From Bank','To Bank']:
            frame[column]=frame[column].astype(str).str.lstrip('0').replace('', '0')
        amount=pd.to_numeric(frame['Amount Paid'],errors='raise')
        usd=amount * frame['Payment Currency'].map(rates)
        if not np.isfinite(usd).all() or (amount<0).any():
            raise ValueError('Missing FX or invalid amount')
        rows=zip([dataset]*len(frame),frame.Timestamp,frame['From Bank'],frame['From Account'],frame['To Bank'],frame['To Account'],amount,frame['Payment Currency'],frame['Payment Format'],usd)
        db.executemany('INSERT INTO transfers VALUES(?,?,?,?,?,?,?,?,?,?)',rows)
        total+=len(frame)
    if total==0:
        raise ValueError(f'No observation transfers found for {dataset}; inspect date parsing and source coverage')
    db.commit()
    return total


def build(path=DATABASE, datasets=None):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix('.building')
    if temporary.exists():
        raise ValueError(f'Prior incomplete build exists: {temporary}; inspect it before retrying')
    db=sqlite3.connect(temporary)
    db.execute('PRAGMA journal_mode=OFF');db.execute('PRAGMA synchronous=OFF')
    db.execute('PRAGMA cache_size=-65536')
    schema(db)
    selected=datasets or VARIANTS
    for dataset in selected:
        source=ROOT/f'data/raw/{dataset}_accounts.csv'
        if not source.exists():
            continue
        print(f'{dataset}: indexing every ownership node',flush=True)
        import_owners(db,dataset,source)
    print('Building ownership lookup indexes',flush=True)
    db.executescript('CREATE INDEX account_lookup ON accounts(dataset,account); CREATE INDEX account_entity ON accounts(dataset,entity);')
    for dataset in selected:
        source=ROOT/f'data/raw/{dataset}_accounts.csv'
        if not source.exists():continue
        model=import_scores(db,dataset)
        print(f'{dataset}: indexing frozen observation transfers',flush=True)
        count=import_transfers(db,dataset)
        window,cohort=configuration(dataset)
        meta=dict(dataset=dataset,ownership_bytes=source.stat().st_size,ownership_mtime_ns=source.stat().st_mtime_ns,
                  snapshot=window,cohort=cohort,model=model,transfers=count,
                  scope='Complete source ownership inventory; transfers restricted to stated observation window')
        db.execute('INSERT INTO metadata VALUES(?,?)',(dataset,json.dumps(meta)))
        db.commit()
        print(f'{dataset}: {count:,} observation transfers',flush=True)
    print('Building transfer lookup indexes and exact bank counts',flush=True)
    finalize(db)
    db.commit(); db.close(); temporary.replace(path)
    print(f'Ready: {path}',flush=True)


def finalize(db):
    db.executescript("""
    CREATE INDEX IF NOT EXISTS account_ranking ON accounts(dataset,score DESC,bank,account);
    CREATE INDEX IF NOT EXISTS transfer_from ON transfers(dataset,fb,fa);
    CREATE INDEX IF NOT EXISTS transfer_to ON transfers(dataset,tb,ta);
    """)
    # A single primary-key scan avoids one full entity-index scan per bank.
    totals=db.execute('SELECT dataset,bank,count(*),count(DISTINCT entity) FROM accounts NOT INDEXED GROUP BY dataset,bank').fetchall()
    db.executemany('UPDATE banks SET accounts=?,entities=? WHERE dataset=? AND bank=?',
                   ((count,entities,dataset,bank) for dataset,bank,count,entities in totals))
    db.commit()


def catalog():
    result=[]
    with connect() as db:
        for dataset in VARIANTS:
            row=db.execute('SELECT value FROM metadata WHERE dataset=?',(dataset,)).fetchone()
            if row is None:
                result.append(dict(dataset=dataset,available=False,reason='Source files not present in this local index'))
                continue
            info=json.loads(row['value'])
            info.update(available=True)
            for kind,table in [('Account','accounts'),('Entity','entities'),('Bank','banks')]:
                info[kind]=db.execute(f'SELECT count(*) FROM {table} WHERE dataset=?',(dataset,)).fetchone()[0]
            info['scored_accounts']=db.execute('SELECT count(*) FROM accounts WHERE dataset=? AND score IS NOT NULL',(dataset,)).fetchone()[0]
            result.append(info)
    return dict(datasets=result,scope='ownership inventory',test_scored=False)


def node_rows(dataset,kind='Account',query='',bank='',offset=0,limit=40,entity=''):
    if dataset not in VARIANTS or kind not in ['Account','Entity','Bank']:
        raise ValueError('Invalid dataset or node kind')
    if not 0<=offset<=10000000 or not 1<=limit<=100 or len(query)>64 or len(bank)>32 or len(entity)>32:
        raise ValueError('Invalid pagination or search')
    table={'Account':'accounts','Entity':'entities','Bank':'banks'}[kind]
    key={'Account':'account','Entity':'entity','Bank':'bank'}[kind]
    terms=['dataset=?'];params=[dataset]
    if query:
        escaped=query.replace('\\','\\\\').replace('%','\\%').replace('_','\\_')
        terms.append(f"{key} LIKE ? ESCAPE '\\'");params.append('%'+escaped+'%')
    if bank:
        if kind=='Account':terms.append('bank=?');params.append(bank)
        elif kind=='Entity':
            terms.append('EXISTS(SELECT 1 FROM accounts a WHERE a.dataset=entities.dataset AND a.entity=entities.entity AND a.bank=?)');params.append(bank)
        else:terms.append('bank=?');params.append(bank)
    if entity and kind=='Account':terms.append('entity=?');params.append(entity)
    where=' AND '.join(terms)
    order='score DESC, bank, account' if kind=='Account' else ('accounts DESC, bank' if kind=='Bank' else 'entity')
    with connect() as db:
        count=db.execute(f'SELECT count(*) FROM {table} WHERE {where}',params).fetchone()[0]
        rows=[dict(r) for r in db.execute(f'SELECT * FROM {table} WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?',params+[limit,offset])]
    for row in rows:
        row['kind']=kind;row['label']=row[key]
        row['id']=json.dumps([dataset,kind,row.get('bank'),row[key]])
        if kind=='Account':row['account_id']=row['account'];row['inbound_txn_count']=None;row['outbound_txn_count']=None
    window,cohort=configuration(dataset)
    return dict(nodes=rows,accounts=rows if kind=='Account' else [],total=count,matches=count,offset=offset,limit=limit,dataset=dataset,split=cohort,snapshot=window)


def node_at(dataset,kind,ordinal):
    if dataset not in VARIANTS or kind not in ['Account','Entity','Bank'] or not 0<=ordinal<=10000000:
        raise ValueError('Invalid source node address')
    table={'Account':'accounts','Entity':'entities','Bank':'banks'}[kind]
    key={'Account':'account','Entity':'entity','Bank':'bank'}[kind]
    order='bank,account' if kind=='Account' else key
    with connect() as db:
        row=db.execute(f'SELECT * FROM {table} NOT INDEXED WHERE dataset=? ORDER BY {order} LIMIT 1 OFFSET ?',[dataset,ordinal]).fetchone()
    if row is None:raise ValueError('Source node ordinal out of range')
    result=dict(row);result.update(kind=kind,label=result[key],ordinal=ordinal)
    return result


def system_network(dataset,account,bank='',limit=12):
    if dataset not in VARIANTS or not 3<=limit<=30 or not account or len(account)>32 or len(bank)>32:
        raise ValueError('Invalid network request')
    with connect() as db:
        owners=db.execute('SELECT * FROM accounts INDEXED BY account_lookup WHERE dataset=? AND account=?'+(' AND bank=?' if bank else ''),[dataset,account]+([bank] if bank else [])).fetchall()
        if len(owners)!=1:raise ValueError('Choose the bank identity for this account number')
        bank=owners[0]['bank']
        metadata=db.execute('SELECT value FROM metadata WHERE dataset=?',(dataset,)).fetchone()
        if metadata is None:raise ValueError('Dataset not indexed')
        meta=json.loads(metadata['value'])
        outgoing=[dict(r) for r in db.execute('SELECT * FROM transfers WHERE dataset=? AND fb=? AND fa=?',[dataset,bank,account])]
        incoming=[dict(r) for r in db.execute('SELECT * FROM transfers WHERE dataset=? AND tb=? AND ta=? AND NOT(fb=? AND fa=?)',[dataset,bank,account,bank,account])]
        own=pd.DataFrame(outgoing+incoming)
        graph=nx.DiGraph(**meta['snapshot']);focal=(bank,account);graph.add_node(focal)
        if not own.empty:
            neighbors={(r.fb,r.fa) for r in own.itertuples()} | {(r.tb,r.ta) for r in own.itertuples()}
            weights={n:0. for n in neighbors if n!=focal}
            for r in own.itertuples():
                n=(r.tb,r.ta) if (r.fb,r.fa)==focal else (r.fb,r.fa)
                if n in weights:weights[n]+=r.usd
            selected=[focal]+sorted(weights,key=lambda n:(-weights[n],n))[:limit-1]
            selected_set=set(selected)
            local=[]
            for b,a in selected:
                local.extend(dict(r) for r in db.execute('SELECT * FROM transfers WHERE dataset=? AND fb=? AND fa=?',[dataset,b,a]) if (r['tb'],r['ta']) in selected_set and (r['fb'],r['fa'])!=(r['tb'],r['ta']))
            for r in local:
                a,b=(r['fb'],r['fa']),(r['tb'],r['ta'])
                if graph.has_edge(a,b):graph[a][b]['txn_count']+=1;graph[a][b]['total_usd']+=r['usd']
                else:graph.add_edge(a,b,txn_count=1,total_usd=r['usd'])
            graph.add_nodes_from(selected)
        else:
            selected=[focal];neighbors={focal}
        elements=[];owner_nodes={};ranked={}
        def nid(kind,*parts):return json.dumps([dataset,kind,*parts],separators=(',',':'))
        for b,a in selected:
            r=db.execute('SELECT a.*,e.name entity_name,b.name bank_name FROM accounts a JOIN entities e ON a.dataset=e.dataset AND a.entity=e.entity JOIN banks b ON a.dataset=b.dataset AND a.bank=b.bank WHERE a.dataset=? AND a.bank=? AND a.account=?',[dataset,b,a]).fetchone()
            if r is None:raise ValueError('Observed bank/account missing from ownership source')
            an,en,bn=nid('Account',b,a),nid('Entity',r['entity']),nid('Bank',b)
            owner_nodes[an]=dict(id=an,kind='Account',label=a,bank=b,focal=(b,a)==focal,score=r['score'],rank=r['rank'],dataset=dataset)
            owner_nodes[en]=dict(id=en,kind='Entity',label=r['entity'],name=r['entity_name'],dataset=dataset)
            owner_nodes[bn]=dict(id=bn,kind='Bank',label=b,name=r['bank_name'],dataset=dataset)
            elements.extend([dict(data=dict(id=f'owns-{an}',source=en,target=an,relation='OWNS',label='OWNS')),dict(data=dict(id=f'held-{an}',source=an,target=bn,relation='HELD_AT',label='HELD_AT'))])
        for index,(a,b,attrs) in enumerate(graph.edges(data=True)):
            elements.append(dict(data=dict(id=f'transfer-{index}',source=nid('Account',*a),target=nid('Account',*b),relation='TRANSFERRED_TO',label=f"{attrs['txn_count']} tx · ${attrs['total_usd']:,.0f}",**attrs)))
        elements=[dict(data=r) for r in owner_nodes.values()]+elements
        transactions=[]
        if not own.empty:
            for r in own.sort_values('timestamp',ascending=False).head(100).itertuples():
                transactions.append(dict(timestamp=r.timestamp,sender=r.fa,receiver=r.ta,direction='out' if (r.fb,r.fa)==focal else 'in',amount=r.amount,currency=r.currency,format=r.format))
    coverage=dict(**meta['snapshot'],displayed_accounts=len(selected),available_accounts=len(neighbors),omitted_accounts=len(neighbors)-len(selected))
    return dict(elements=elements,coverage=coverage,account=account,bank=bank,transactions=transactions,transaction_count=len(own),dataset=dataset,split=meta['cohort'],model=meta['model'],ownership_only=own.empty)


@lru_cache(maxsize=12)
def bank_flows(dataset, limit=20, database=None):
    """Largest bank-to-bank flows across the indexed observation window."""
    if dataset not in VARIANTS or not 1 <= limit <= 50:
        raise ValueError('Invalid bank-flow request')
    with connect(database) as db:
        rows = db.execute('''
            SELECT t.fb source, sb.name source_name, t.tb target, tb.name target_name,
                   count(*) txn_count, sum(t.usd) total_usd
            FROM transfers t
            JOIN banks sb ON sb.dataset=t.dataset AND sb.bank=t.fb
            JOIN banks tb ON tb.dataset=t.dataset AND tb.bank=t.tb
            WHERE t.dataset=?
            GROUP BY t.fb,t.tb
            ORDER BY total_usd DESC,t.fb,t.tb
            LIMIT ?
        ''', [dataset, limit]).fetchall()
        metadata = db.execute('SELECT value FROM metadata WHERE dataset=?', [dataset]).fetchone()
    if metadata is None:
        raise ValueError('Dataset not indexed')
    meta = json.loads(metadata['value'])
    return dict(dataset=dataset, flows=[dict(row) for row in rows], displayed=len(rows),
                transaction_count=meta['transfers'], snapshot=meta['snapshot'])


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--build',action='store_true');args=parser.parse_args()
    if args.build:build()


@lru_cache(maxsize=3)
def bank_layout_bytes(dataset, database=None):
    """Binary little-endian int32 layout feed for the 3D inventory.

    Account ordinals are ordered by (bank, account) and bank ordinals by bank, so the accounts of bank k
    are one contiguous run. Payload: [n_banks, n_entities, accounts_per_bank * n_banks,
    primary_bank_index_per_entity * n_entities]. An entity's primary bank is the bank holding most of its
    accounts (ties: lowest bank id); 30-40% of entities hold accounts at several banks, so this is one
    placement per entity, not all of its relationships.
    """
    if dataset not in VARIANTS:
        raise ValueError('Invalid dataset')
    with connect(database) as db:
        banks = [r[0] for r in db.execute('SELECT bank FROM banks WHERE dataset=? ORDER BY bank', [dataset])]
        if not banks:
            raise ValueError('Dataset has no indexed banks')
        index = {bank: i for i, bank in enumerate(banks)}
        counts = [0] * len(banks)
        for bank, n in db.execute('SELECT bank, count(*) FROM accounts WHERE dataset=? GROUP BY bank', [dataset]):
            if bank not in index:
                raise ValueError('An account references a bank that is missing from the bank table')
            counts[index[bank]] = n
        total = db.execute('SELECT count(*) FROM accounts WHERE dataset=?', [dataset]).fetchone()[0]
        if sum(counts) != total:
            raise ValueError('Account counts per bank do not reconcile to the account total')
        entities = [r[0] for r in db.execute('SELECT entity FROM entities WHERE dataset=? ORDER BY entity', [dataset])]
        best = {}
        for entity, bank, n in db.execute('SELECT entity, bank, count(*) FROM accounts INDEXED BY account_entity '
                                          'WHERE dataset=? GROUP BY entity, bank', [dataset]):
            if entity not in best or n > best[entity][1]:
                best[entity] = (index[bank], n)
        primary = [best[e][0] if e in best else -1 for e in entities]
    payload = np.asarray([len(banks), len(entities)] + counts + primary, dtype='<i4')
    return payload.tobytes()


def catalog_preview(dataset, limit=20):
    """Knowledge-graph preview from the local catalog; used when Neo4j is not available (e.g. demo bundle).

    Same element format as the Neo4j preview: one seed account with its transfer neighbours (up to ``limit``
    accounts), their owners (OWNS) and banks (HELD_AT) from the ownership index. The seed prefers an account that
    has indexed transfers so the preview shows real TRANSFERRED_TO edges.
    """
    if dataset not in VARIANTS:
        raise ValueError('Unknown dataset')
    with connect() as db:
        row = db.execute('SELECT fb, fa FROM transfers WHERE dataset=? LIMIT 1', [dataset]).fetchone() \
            or db.execute('SELECT bank, account FROM accounts WHERE dataset=? LIMIT 1', [dataset]).fetchone()
        if row is None:
            raise ValueError('Dataset is not indexed')
        bank, account = row[0], row[1]
        totals = {kind: db.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                  for kind, table in [('Account', 'accounts'), ('Entity', 'entities'), ('Bank', 'banks')]}
    network = system_network(dataset, account, bank, limit)
    return dict(elements=network['elements'], counts=totals, dataset=dataset, seed=dict(bank=bank, account=account),
                browser_url=None, source='catalog',
                scope='Preview from the local index (no Neo4j): one seed account, its transfer neighbours, owners and banks.')
