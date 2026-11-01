import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))

import make_demo_bundle as bundle  # noqa: E402
import run_demo  # noqa: E402
from src.visualization import investigation_server as server  # noqa: E402
from src.visualization import system_catalog as catalog  # noqa: E402

META = {'snapshot': {'observation_start': '2022-09-03 00:00:00', 'observation_end': '2022-09-06 23:59:59'},
        'cohort': 'September observation', 'model': 'test model', 'transfers': 2}


def full_catalog(path):
    db = sqlite3.connect(path)
    catalog.schema(db)
    for dataset in ('HI-Small', 'HI-Large'):
        db.executemany('INSERT INTO banks(dataset,bank,name,accounts,entities) VALUES(?,?,?,?,?)',
                       [(dataset, 'b1', 'Bank 1', 2, 2), (dataset, 'b2', 'Bank 2', 1, 1)])
        db.executemany('INSERT INTO entities VALUES(?,?,?)', [(dataset, 'e1', 'Owner 1'), (dataset, 'e2', 'Owner 2')])
        db.executemany('INSERT INTO accounts VALUES(?,?,?,?,?,?)',
                       [(dataset, 'b1', 'a1', 'e1', 0.9, 1), (dataset, 'b1', 'a2', 'e2', 0.5, 2), (dataset, 'b2', 'a3', 'e1', None, None)])
        db.executemany('INSERT INTO transfers VALUES(?,?,?,?,?,?,?,?,?,?)',
                       [(dataset, '2022-09-04 10:00:00', 'b1', 'a1', 'b1', 'a2', 5.0, 'USD', 'ACH', 5.0),
                        (dataset, '2022-09-05 11:00:00', 'b1', 'a2', 'b2', 'a3', 7.0, 'USD', 'ACH', 7.0)])
        db.execute('INSERT INTO metadata VALUES(?,?)', (dataset, json.dumps(META)))
    db.execute('CREATE INDEX account_lookup ON accounts(dataset,account)')
    db.execute('CREATE INDEX account_entity ON accounts(dataset,entity)')
    db.commit(); db.close()


def test_demo_catalog_keeps_ownership_and_drops_only_excluded_transfers(tmp_path):
    source, target = tmp_path / 'full.sqlite', tmp_path / 'demo.sqlite'
    full_catalog(source)
    counts = bundle.build_demo_catalog(source, target, ('HI-Large',))
    assert counts['accounts'] == {'HI-Small': 3, 'HI-Large': 3}
    assert counts['transfers'] == {'HI-Small': 2}                      # HI-Large transfers dropped
    db = sqlite3.connect(target)
    meta = json.loads(db.execute("SELECT value FROM metadata WHERE dataset='HI-Large'").fetchone()[0])
    assert meta['transfers'] == 0 and 'ownership only' in meta['demo_note']
    assert json.loads(db.execute("SELECT value FROM metadata WHERE dataset='HI-Small'").fetchone()[0])['transfers'] == 2
    names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    assert {'account_lookup', 'account_entity', 'account_ranking', 'transfer_from', 'transfer_to'} <= names


def test_demo_catalog_rejects_bad_input(tmp_path):
    with pytest.raises(FileNotFoundError):
        bundle.build_demo_catalog(tmp_path / 'missing.sqlite', tmp_path / 'x.sqlite')
    source = tmp_path / 'full.sqlite'
    full_catalog(source)
    with pytest.raises(ValueError):
        bundle.build_demo_catalog(source, tmp_path / 'x.sqlite', ('not-a-dataset',))


def test_zip_layout_mirrors_the_repository_and_requires_a_built_frontend(tmp_path):
    slim = tmp_path / 'catalog.sqlite'; slim.write_bytes(b'sqlite')
    dist = tmp_path / 'dist'; (dist / 'assets').mkdir(parents=True)
    (dist / 'index.html').write_text('<html/>'); (dist / 'assets' / 'app.js').write_text('1')
    digest = bundle.write_zip(slim, dist, tmp_path / 'b.zip')
    assert len(digest) == 64
    names = set(zipfile.ZipFile(tmp_path / 'b.zip').namelist())
    assert {'data/processed/investigation_catalog/catalog.sqlite', 'app/web/dist/index.html',
            'app/web/dist/assets/app.js', 'DEMO_README.txt'} <= names
    with pytest.raises(FileNotFoundError):
        bundle.write_zip(slim, tmp_path / 'nodist', tmp_path / 'c.zip')


def test_run_demo_helpers(tmp_path):
    assert len(run_demo.missing_files(tmp_path)) == 2
    for path, _ in run_demo.required_files(tmp_path):
        path.parent.mkdir(parents=True, exist_ok=True); path.write_text('x')
    assert run_demo.missing_files(tmp_path) == []
    assert str(run_demo.venv_python(tmp_path / 'v')).endswith(('Scripts/python.exe', 'Scripts\\python.exe', 'bin/python'))
    first = tmp_path / 'req.txt'; first.write_text('a==1')
    before = run_demo.requirements_fingerprint(first); first.write_text('a==2')
    assert run_demo.requirements_fingerprint(first) != before
    assert run_demo.REQUIREMENTS.exists()


def test_kg_preview_falls_back_to_catalog_when_neo4j_is_unavailable(tmp_path, monkeypatch):
    path = tmp_path / 'full.sqlite'; full_catalog(path)
    monkeypatch.setattr(catalog, 'DATABASE', path)
    from src.visualization import neo4j_service

    def offline(dataset):
        raise ConnectionError('Neo4j is offline')
    monkeypatch.setattr(neo4j_service, 'preview', offline)
    result = server.api_payload('/api/kg-preview', {'dataset': ['HI-Small']})
    assert result['source'] == 'catalog' and result['browser_url'] is None
    relations = {e['data'].get('relation') for e in result['elements']}
    assert {'OWNS', 'HELD_AT', 'TRANSFERRED_TO'} <= relations
    assert result['counts'] == {'Account': 6, 'Entity': 4, 'Bank': 4}

    def unknown(dataset):
        raise ValueError('Unknown dataset')
    monkeypatch.setattr(neo4j_service, 'preview', unknown)
    with pytest.raises(ValueError):
        server.api_payload('/api/kg-preview', {'dataset': ['nope']})


def test_catalog_opens_from_paths_with_spaces_and_special_characters(tmp_path):
    folder = tmp_path / 'my catalog #1 100%'; folder.mkdir()
    path = folder / 'catalog.sqlite'; full_catalog(path)
    assert catalog.read_only_uri(path).startswith('file:///') and ' ' not in catalog.read_only_uri(path)
    with catalog.connect(path) as db:
        assert db.execute('SELECT count(*) FROM accounts').fetchone()[0] == 6
    bundle.build_demo_catalog(path, folder / 'demo.sqlite')            # ATTACH uses the same URI helper


def test_frontend_files_get_fixed_content_types(monkeypatch):
    import mimetypes
    monkeypatch.setattr(mimetypes, 'guess_type', lambda *a, **k: ('text/plain', None))   # a Windows registry gone wrong
    assert server.content_type_for(Path('assets/index-abc.js')) == 'text/javascript'
    assert server.content_type_for(Path('assets/index-abc.CSS')) == 'text/css'
    assert server.content_type_for(Path('index.html')) == 'text/html'
    assert server.content_type_for(Path('data.unknownext')) == 'text/plain'                # unknown falls back as before


class _Done:
    def __init__(self, returncode=0, stdout=''):
        self.returncode, self.stdout = returncode, stdout


def test_docker_status_reports_each_failure_without_raising(monkeypatch):
    import subprocess
    monkeypatch.setattr(run_demo.shutil, 'which', lambda name: None)
    ready, message = run_demo.docker_status()
    assert not ready and 'not installed' in message
    monkeypatch.setattr(run_demo.shutil, 'which', lambda name: '/usr/bin/docker')
    monkeypatch.setattr(run_demo.subprocess, 'run', lambda *a, **k: _Done(1))
    assert 'not running' in run_demo.docker_status()[1]
    monkeypatch.setattr(run_demo.subprocess, 'run', lambda *a, **k: _Done(0, str(2 * 10**9)))
    ready, message = run_demo.docker_status()
    assert not ready and 'GB of memory' in message
    monkeypatch.setattr(run_demo.subprocess, 'run', lambda *a, **k: _Done(0, str(8 * 10**9)))
    assert run_demo.docker_status()[0]

    def hang(*a, **k):
        raise subprocess.TimeoutExpired('docker', 30)
    monkeypatch.setattr(run_demo.subprocess, 'run', hang)
    assert not run_demo.docker_status()[0]


def test_failed_neo4j_start_does_not_stop_the_app(monkeypatch, tmp_path):
    import subprocess

    def fail(*a, **k):
        raise subprocess.CalledProcessError(1, 'start_kg')
    monkeypatch.setattr(run_demo.subprocess, 'check_call', fail)
    assert run_demo.start_neo4j(tmp_path / 'python') is False


def test_neo4j_csv_export_is_utf8(tmp_path):
    from src.visualization.neo4j_catalog import export_catalog
    path = tmp_path / 'full.sqlite'; full_catalog(path)
    with sqlite3.connect(path) as db:
        db.execute("UPDATE entities SET name='บริษัท ทดสอบ จำกัด' WHERE entity='e1'"); db.commit()
    export_catalog(path, tmp_path / 'csv')
    assert 'บริษัท ทดสอบ จำกัด' in (tmp_path / 'csv' / 'entities.csv').read_text(encoding='utf-8')
