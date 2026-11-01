"""Stream the frozen SQLite inventory into Neo4j's native bulk-import format."""
import argparse
import csv
import json
from pathlib import Path

from src.visualization.system_catalog import DATABASE, ROOT, connect

EXPORT = ROOT / 'data/processed/neo4j/import'


def identity(*parts):
    return json.dumps(parts, ensure_ascii=False, separators=(',', ':'))


def export_catalog(database=DATABASE, destination=EXPORT):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    counts = {}
    with connect(database) as db:
        def write(name, header, rows):
            count = 0
            with (destination / name).open('w', newline='', encoding='utf-8') as stream:
                writer = csv.writer(stream)
                writer.writerow(header)
                for row in rows:
                    writer.writerow(row)
                    count += 1
            counts[name] = count
            print(f'{name}: {count:,}', flush=True)

        write('accounts.csv', ['uid:ID(Account)', 'dataset', 'bank', 'account', 'score:double', 'rank:long'],
              ((identity(d,b,a),d,b,a,s,r) for d,b,a,s,r in db.execute(
                  'SELECT dataset,bank,account,score,rank FROM accounts NOT INDEXED')))
        write('entities.csv', ['uid:ID(Entity)', 'dataset', 'entity', 'name'],
              ((identity(d,e),d,e,n) for d,e,n in db.execute('SELECT dataset,entity,name FROM entities')))
        write('banks.csv', ['uid:ID(Bank)', 'dataset', 'bank', 'name'],
              ((identity(d,b),d,b,n) for d,b,n in db.execute('SELECT dataset,bank,name FROM banks')))
        write('owns.csv', [':START_ID(Entity)', ':END_ID(Account)'],
              ((identity(d,e),identity(d,b,a)) for d,b,a,e in db.execute('SELECT dataset,bank,account,entity FROM accounts NOT INDEXED')))
        write('held_at.csv', [':START_ID(Account)', ':END_ID(Bank)'],
              ((identity(d,b,a),identity(d,b)) for d,b,a in db.execute('SELECT dataset,bank,account FROM accounts NOT INDEXED')))
        write('transfers.csv', [':START_ID(Account)', ':END_ID(Account)', 'dataset', 'timestamp', 'amount:double', 'currency', 'format', 'usd:double'],
              ((identity(d,fb,fa),identity(d,tb,ta),d,t,amount,currency,fmt,usd)
               for d,t,fb,fa,tb,ta,amount,currency,fmt,usd in db.execute('SELECT * FROM transfers')))
        metadata = [json.loads(row[0]) for row in db.execute('SELECT value FROM metadata ORDER BY dataset')]
    manifest = dict(counts=counts, datasets=metadata,
                    source={'bytes':Path(database).stat().st_size, 'mtime_ns':Path(database).stat().st_mtime_ns},
                    scope='Complete ownership; only frozen observation transfers. No held-out evaluation.')
    (destination / 'manifest.json').write_text(json.dumps(manifest, indent=2))
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--database', type=Path, default=DATABASE)
    parser.add_argument('--destination', type=Path, default=EXPORT)
    args = parser.parse_args()
    export_catalog(args.database, args.destination)
