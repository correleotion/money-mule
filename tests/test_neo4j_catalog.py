import csv
import json
import sqlite3

import pytest

from src.visualization.neo4j_catalog import export_catalog, identity
from src.visualization.system_catalog import schema


def test_export_preserves_namespace_ownership_and_duplicate_transfers(tmp_path):
    database = tmp_path/'catalog.sqlite'
    with sqlite3.connect(database) as db:
        schema(db)
        for dataset in ['HI-Small','HI-Large']:
            db.executemany('INSERT INTO accounts VALUES(?,?,?,?,?,?)',[(dataset,'1','ABC','E',.3,1),(dataset,'2','ABC','E',None,None)])
            db.execute('INSERT INTO entities VALUES(?,?,?)',(dataset,'E','Quoted, "owner"'))
            db.executemany('INSERT INTO banks(dataset,bank,name) VALUES(?,?,?)',[(dataset,'1','Bank1'),(dataset,'2','Bank2')])
            db.execute('INSERT INTO metadata VALUES(?,?)',(dataset,json.dumps({'dataset':dataset})))
            db.executemany('INSERT INTO transfers VALUES(?,?,?,?,?,?,?,?,?,?)',[(dataset,'2022-09-03','1','ABC','2','ABC',5,'USD','ACH',5)]*2)
    output = tmp_path/'export'
    manifest = export_catalog(database, output)
    def rows(name):
        with (output/name).open(newline='') as stream:
            return list(csv.DictReader(stream))
    ids = [row['uid:ID(Account)'] for row in rows('accounts.csv')]
    assert len(ids) == len(set(ids)) == 4
    assert identity('HI-Small','1','ABC') != identity('HI-Small','2','ABC')
    assert manifest['counts']['owns.csv'] == manifest['counts']['held_at.csv'] == 4
    transfers = rows('transfers.csv')
    assert len(transfers) == 4 and transfers[0] == transfers[1]
    assert all(row[':START_ID(Account)'] in ids and row[':END_ID(Account)'] in ids for row in transfers)
    assert rows('entities.csv')[0]['name'] == 'Quoted, "owner"'
    assert rows('accounts.csv')[1]['score:double'] == ''
    with pytest.raises(FileExistsError):
        export_catalog(database, output)
