import json
import sqlite3

import pandas as pd
import pytest

from src.visualization import system_catalog as catalog


@pytest.fixture
def database(tmp_path,monkeypatch):
    path=tmp_path/'catalog.sqlite';db=sqlite3.connect(path);catalog.schema(db)
    db.execute('CREATE INDEX account_lookup ON accounts(dataset,account)')
    for dataset in ['HI-Small','HI-Large']:
        db.executemany('INSERT INTO banks(dataset,bank,name,accounts,entities) VALUES(?,?,?,?,?)',[(dataset,'1','Bank 1',2,2),(dataset,'2','Bank 2',1,1)])
        db.executemany('INSERT INTO entities VALUES(?,?,?)',[(dataset,'E1','Owner one'),(dataset,'E2','Owner two'),(dataset,'E3','Unobserved owner')])
        db.executemany('INSERT INTO accounts VALUES(?,?,?,?,?,?)',[(dataset,'1','ABC','E1',.2,1),(dataset,'2','ABC','E2',None,None),(dataset,'1','DEF','E3',None,None)])
        meta=dict(dataset=dataset,snapshot=catalog.SMALL_WINDOW,cohort='fixture observation',model=None,transfers=2)
        db.execute('INSERT INTO metadata VALUES(?,?)',(dataset,json.dumps(meta)))
        db.executemany('INSERT INTO transfers VALUES(?,?,?,?,?,?,?,?,?,?)',[(dataset,'2022-09-03 12:00:00','1','ABC','2','ABC',5,'US Dollar','ACH',5),(dataset,'2022-09-03 12:00:00','1','ABC','2','ABC',5,'US Dollar','ACH',5)])
    db.commit();db.close();monkeypatch.setattr(catalog,'DATABASE',path)
    return path


def test_complete_inventory_and_namespace_and_unscored_nodes(database):
    result=catalog.catalog();small=next(d for d in result['datasets'] if d['dataset']=='HI-Small')
    assert (small['Account'],small['Entity'],small['Bank'])==(3,3,2)
    assert small['scored_accounts']==1
    assert not next(d for d in result['datasets'] if d['dataset']=='HI-Medium')['available']
    first=catalog.node_rows('HI-Small',limit=2)
    second=catalog.node_rows('HI-Small',limit=2,offset=2)
    assert first['total']==3 and len(first['nodes'])==2 and len(second['nodes'])==1
    ids={r['id'] for r in first['nodes']+second['nodes']}
    assert len(ids)==3
    assert not ids & {r['id'] for r in catalog.node_rows('HI-Large')['nodes']}
    assert catalog.node_rows('HI-Small',bank='2')['total']==1
    assert catalog.node_rows('HI-Small',entity='E3')['nodes'][0]['account']=='DEF'
    assert catalog.node_rows('HI-Small',query='%')['total']==0
    with pytest.raises(ValueError):catalog.node_rows('not-a-dataset')
    with pytest.raises(ValueError):catalog.node_rows('HI-Small',offset=-1)


def test_bank_identity_duplicate_transfers_and_ownership_only(database):
    with pytest.raises(ValueError,match='bank identity'):catalog.system_network('HI-Small','ABC')
    payload=catalog.system_network('HI-Small','ABC','1')
    account_nodes=[e['data'] for e in payload['elements'] if e['data'].get('kind')=='Account']
    assert len(account_nodes)==2 and len({n['id'] for n in account_nodes})==2
    transfer=[e['data'] for e in payload['elements'] if e['data'].get('relation')=='TRANSFERRED_TO'][0]
    assert transfer['txn_count']==2 and transfer['total_usd']==10
    assert payload['transaction_count']==2
    unobserved=catalog.system_network('HI-Small','DEF','1')
    assert unobserved['ownership_only'] and unobserved['transaction_count']==0
    assert len(unobserved['elements'])==5
    assert all('score' not in n['data'] or n['data']['score'] is None for n in unobserved['elements'])


def test_bank_flows_aggregate_the_whole_observation_window(database):
    result=catalog.bank_flows('HI-Small',database=str(database))
    assert result['transaction_count']==2
    assert result['flows']==[dict(source='1',source_name='Bank 1',target='2',target_name='Bank 2',txn_count=2,total_usd=10)]


def test_large_partition_dedup_keeps_identical_real_rows(tmp_path,monkeypatch):
    from src.models.hi_large_experiment import bucket
    import yaml
    monkeypatch.setattr(catalog,'ROOT',tmp_path)
    work=tmp_path/'data/interim/hi_large_experiment';work.mkdir(parents=True)
    config=dict(dataset='HI-Large',snapshots={},partitions=2,transaction_bytes=42)
    (work/'prepared.json').write_text(json.dumps({'preparation_config':config}))
    configs=tmp_path/'configs';configs.mkdir();(configs/'hi_large_experiment.yml').write_text(yaml.safe_dump(config))
    sender='ABC';sender_bucket=int(bucket(pd.Series([sender]),2)[0])
    receiver=next(str(i) for i in range(100) if int(bucket(pd.Series([str(i)]),2)[0])!=sender_bucket)
    frame=pd.DataFrame({'From Account':[sender,sender],'To Account':[receiver,receiver],'Amount Paid':[5,5]})
    for i in range(2):frame.to_csv(work/f'part_{i:02d}.csv.gz',index=False)
    result=pd.concat(catalog.transaction_frames('HI-Large'),ignore_index=True)
    assert len(result)==2 and result['Amount Paid'].sum()==10


def test_score_update_uses_account_index(database):
    with catalog.connect() as db:
        plan=db.execute('EXPLAIN QUERY PLAN UPDATE accounts INDEXED BY account_lookup SET score=?,rank=? WHERE dataset=? AND account=?',[.3,1,'HI-Small','ABC']).fetchall()
        assert any('account_lookup' in row[3] for row in plan)


def test_raw_slash_dates_are_normalized_and_only_observation_rows_import(tmp_path,monkeypatch):
    monkeypatch.setattr(catalog,'ROOT',tmp_path)
    raw=tmp_path/'data/raw';raw.mkdir(parents=True)
    columns=['Timestamp','From Bank','Account','To Bank','Account','Amount Received','Receiving Currency','Amount Paid','Payment Currency','Payment Format','Is Laundering']
    pd.DataFrame([
        ['2022/09/01 12:00','01','AAA','02','BBB',1,'US Dollar',1,'US Dollar','ACH',0],
        ['2022/09/03 12:00','01','AAA','02','BBB',5,'US Dollar',5,'US Dollar','ACH',0],
        ['2022/09/07 12:00','01','AAA','02','CCC',9,'US Dollar',9,'US Dollar','ACH',1]
    ],columns=columns).to_csv(raw/'HI-Small_Trans.csv',index=False)
    db=sqlite3.connect(':memory:');catalog.schema(db)
    assert catalog.import_transfers(db,'HI-Small')==1
    assert db.execute('SELECT timestamp,fb,ta,usd FROM transfers').fetchall()==[('2022-09-03 12:00:00','1','BBB',5.)]


def test_finalize_counts_banks_in_single_grouped_scan(database):
    with sqlite3.connect(database) as db:
        catalog.finalize(db)
        assert db.execute("SELECT bank,accounts,entities FROM banks WHERE dataset='HI-Small' ORDER BY bank").fetchall()==[('1',2,2),('2',1,1)]
        plan=db.execute('EXPLAIN QUERY PLAN SELECT dataset,bank,count(*),count(DISTINCT entity) FROM accounts NOT INDEXED GROUP BY dataset,bank').fetchall()
        assert not any('CORRELATED' in row[3] for row in plan)


def test_point_ordinals_map_every_real_node_without_merging_banks(database):
    rows=[catalog.node_at('HI-Small','Account',i) for i in range(3)]
    assert [(r['bank'],r['account']) for r in rows]==[('1','ABC'),('1','DEF'),('2','ABC')]
    for kind,count in [('Account',3),('Entity',3),('Bank',2)]:
        assert len({json.dumps(catalog.node_at('HI-Small',kind,i),sort_keys=True) for i in range(count)})==count
        with pytest.raises(ValueError,match='out of range'):catalog.node_at('HI-Small',kind,count)
    with pytest.raises(ValueError):catalog.node_at('HI-Small','Account',-1)
