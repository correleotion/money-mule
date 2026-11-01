"""Build a small demo bundle so a teammate can run the investigation workspace on their own computer.

Keeps the complete ownership inventory (accounts, entities, banks, saved scores) of every dataset, and the
observation transfers of every dataset EXCEPT the ones listed in --exclude-transfers (default HI-Large, which is
~70% of the transfer rows). No raw source files and no Neo4j data are included.

Run on the machine that has the full catalog:  python scripts/make_demo_bundle.py
Output: <out>/aml-demo-bundle.zip, laid out so it can be unzipped at the repository root.
"""
import argparse
import hashlib
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.visualization.system_catalog import DATABASE, VARIANTS, bank_layout_bytes, read_only_uri, schema  # noqa: E402

CATALOG_ARCNAME = 'data/processed/investigation_catalog/catalog.sqlite'
README_TEXT = """AML demo bundle
================
1. Get the repository branch (git clone, then: git switch ui/command-center).
2. Unzip this file at the repository root (the folders data/ and app/ merge into the project).
3. Run:   python scripts/run_demo.py        (Windows: py scripts/run_demo.py)
   It needs Python 3.11+ and internet for the first run (it installs 4 packages into .venv-demo).
4. The browser opens http://127.0.0.1:8765

Not included: raw data, the Neo4j database, transfers of the excluded dataset(s). Everything is synthetic.
Scores are research ranking scores, not probabilities and not a finding about any person.
"""


def build_demo_catalog(source, target, exclude_transfers=('HI-Large',)):
    """Copy the full catalog into a smaller one. Returns {table: {dataset: rows}} for verification."""
    source, target = Path(source), Path(target)
    if not source.exists():
        raise FileNotFoundError(f'Full catalog not found: {source}')
    bad = [d for d in exclude_transfers if d not in VARIANTS]
    if bad:
        raise ValueError(f'Unknown dataset(s) to exclude: {bad}')
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        target.unlink()
    db = sqlite3.connect(str(target), uri=True)
    db.executescript('PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;')
    schema(db)
    db.execute('ATTACH DATABASE ? AS src', [read_only_uri(source)])
    for table in ('accounts', 'entities', 'banks'):
        db.execute(f'INSERT INTO {table} SELECT * FROM src.{table}')
    marks = ','.join('?' * len(exclude_transfers))
    db.execute(f'INSERT INTO transfers SELECT * FROM src.transfers WHERE dataset NOT IN ({marks})', list(exclude_transfers))
    for dataset, value in db.execute('SELECT dataset, value FROM src.metadata').fetchall():
        meta = json.loads(value)
        if dataset in exclude_transfers:
            meta.update(transfers=0, demo_note='Transfers of this dataset are not part of the demo bundle (ownership only).')
        db.execute('INSERT INTO metadata VALUES(?,?)', (dataset, json.dumps(meta)))
    db.commit()
    db.executescript("""
    CREATE INDEX account_lookup ON accounts(dataset,account);
    CREATE INDEX account_entity ON accounts(dataset,entity);
    CREATE INDEX account_ranking ON accounts(dataset,score DESC,bank,account);
    CREATE INDEX transfer_from ON transfers(dataset,fb,fa);
    CREATE INDEX transfer_to ON transfers(dataset,tb,ta);
    """)
    db.commit()
    counts = {t: dict(db.execute(f'SELECT dataset, count(*) FROM {t} GROUP BY dataset').fetchall())
              for t in ('accounts', 'entities', 'banks', 'transfers')}
    full = sqlite3.connect(read_only_uri(source), uri=True)
    for table in ('accounts', 'entities', 'banks'):
        expected = dict(full.execute(f'SELECT dataset, count(*) FROM {table} GROUP BY dataset').fetchall())
        if counts[table] != expected:
            raise RuntimeError(f'{table} row counts differ from the full catalog')
    expected = dict(full.execute('SELECT dataset, count(*) FROM transfers GROUP BY dataset').fetchall())
    for dataset, rows in expected.items():
        want = 0 if dataset in exclude_transfers else rows
        if counts['transfers'].get(dataset, 0) != want:
            raise RuntimeError(f'transfers for {dataset} do not match the expectation')
    full.close(); db.close()
    for dataset in counts['accounts']:      # the 3D layout feed must still reconcile on the slim catalog
        bank_layout_bytes.cache_clear()
        bank_layout_bytes(dataset, str(target))
    return counts


def write_zip(catalog, dist, zip_path):
    dist = Path(dist)
    if not (dist / 'index.html').exists():
        raise FileNotFoundError(f'Frontend is not built ({dist}); run: cd app/web && npm ci && npm run build')
    zip_path = Path(zip_path)
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        archive.write(catalog, CATALOG_ARCNAME)
        for path in sorted(dist.rglob('*')):
            if path.is_file():
                archive.write(path, 'app/web/dist/' + path.relative_to(dist).as_posix())
        archive.writestr('DEMO_README.txt', README_TEXT)
    digest = hashlib.sha256()
    with zip_path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--catalog', default=str(DATABASE))
    parser.add_argument('--dist', default=str(ROOT / 'app/web/dist'))
    parser.add_argument('--out', default=str(ROOT / 'data/processed/demo-bundle'))
    parser.add_argument('--exclude-transfers', nargs='*', default=['HI-Large'])
    args = parser.parse_args()
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    slim = out / 'catalog.sqlite'
    print('Building slim catalog...', flush=True)
    counts = build_demo_catalog(args.catalog, slim, tuple(args.exclude_transfers))
    print(json.dumps(counts, indent=1))
    zip_path = out / 'aml-demo-bundle.zip'
    print('Zipping...', flush=True)
    digest = write_zip(slim, args.dist, zip_path)
    print(f'catalog.sqlite: {slim.stat().st_size / 1048576:,.0f} MB | zip: {zip_path.stat().st_size / 1048576:,.0f} MB')
    print(f'zip: {zip_path}\nsha256: {digest}')


if __name__ == '__main__':
    main()
