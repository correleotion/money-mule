import sqlite3

import numpy as np
import pytest

from src.visualization.system_catalog import bank_layout_bytes, schema


def _db(path, accounts, banks=('b1', 'b2', 'b3'), entities=('e1', 'e2', 'e3')):
    db = sqlite3.connect(path)
    schema(db)
    db.execute('CREATE INDEX account_entity ON accounts(dataset,entity)')
    db.executemany('INSERT INTO banks(dataset,bank,name) VALUES("HI-Small",?,?)', [(b, b) for b in banks])
    db.executemany('INSERT INTO entities(dataset,entity,name) VALUES("HI-Small",?,?)', [(e, e) for e in entities])
    db.executemany('INSERT INTO accounts(dataset,bank,account,entity) VALUES("HI-Small",?,?,?)', accounts)
    db.commit()
    db.close()


def test_counts_are_contiguous_and_entities_use_their_largest_bank(tmp_path):
    path = tmp_path / 'catalog.sqlite'
    _db(path, [('b1', 'a1', 'e1'), ('b1', 'a2', 'e1'), ('b2', 'a3', 'e1'),   # e1: 2 at b1, 1 at b2 -> b1
               ('b3', 'a4', 'e2'), ('b2', 'a5', 'e2'),                        # e2: tie b2/b3 -> lowest id b2
               ('b3', 'a6', 'e3')])
    values = np.frombuffer(bank_layout_bytes('HI-Small', str(path)), dtype='<i4')
    n_banks, n_entities = values[:2]
    assert (n_banks, n_entities) == (3, 3)
    assert values[2:5].tolist() == [2, 2, 2]               # accounts per bank, in bank order
    assert values[5:].tolist() == [0, 1, 2]                # primary bank index per entity, in entity order
    assert values[2:5].sum() == 6


def test_rejects_unknown_dataset_and_unreconciled_counts(tmp_path):
    path = tmp_path / 'catalog.sqlite'
    _db(path, [('b1', 'a1', 'e1'), ('zzz', 'a2', 'e1')])   # account at a bank that is not in the banks table
    with pytest.raises(ValueError):
        bank_layout_bytes('not-a-dataset', str(path))
    with pytest.raises(ValueError, match='missing from the bank table'):
        bank_layout_bytes('HI-Small', str(path))
