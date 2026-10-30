# Local Knowledge Graph

The local graph database is Neo4j Community 5.26 (Docker image pinned by digest).
Neo4j Browser is the vendor's graph query/exploration application. This setup
uses Browser, not the separately licensed Bloom server product.

## Open

- Investigation dashboard: http://127.0.0.1:8765
- Neo4j Browser: http://127.0.0.1:7474/browser/
- Bolt: neo4j://127.0.0.1:7687
- Username: `neo4j`. The generated password is stored locally in
  `data/processed/neo4j/connection.env` after `NEO4J_AUTH=neo4j/`.
  This file has mode 0600 and is gitignored. Do not paste it into reports.

The dashboard's first graph reads actual Neo4j relationships with a bounded
preview (up to 20 adjacent accounts). The full individual-node inventory is
below it. Browser can query the complete database, but its canvas is intended
for selected subgraphs; do not request millions of paths in one result frame.

## Schema and scope

- `(Entity)-[:OWNS]->(Account)-[:HELD_AT]->(Bank)` from all ownership rows.
- `(Account)-[:TRANSFERRED_TO]->(Account)` for every indexed observation
  transaction, retaining timestamp, amount, currency, format and USD value.
- One relationship per source transaction: identical genuine transactions
  remain separate relationships. Do not sum amounts across different currencies;
  use `usd` for conversion with the existing frozen FX provenance.
- Nodes use dataset-scoped IDs; Account also includes bank identity. Separate
  simulated datasets never share an account, entity or bank node.
- HI-Small and LI-Small transfers: September 3–6 2022. HI-Large transfers:
  August 3–6 2022. Ownership is complete; transfers are explicitly windowed.
- No test-set scoring, new fitting or label inference. A score is research
  prioritization evidence, not confirmation of criminal activity.

## Start / rebuild

```sh
.venv/bin/python scripts/start_kg.py
MPLCONFIGDIR=/tmp/money-mule-mpl .venv/bin/python -m src.visualization.investigation_server
```

Start Docker Desktop first. The startup script streams the read-only SQLite
catalog into native bulk-import CSVs, imports into an empty store, creates
identity constraints/indexes, checks each node/relationship count, then writes
`data/processed/neo4j/verified.json`. It never overwrites an existing graph.
A failed export/import must be inspected before retrying. Retain source
`manifest.json` and its dataset/window provenance. Restarting uses the existing
container and credentials. Stop only this service with `docker stop money-mule-kg`.

The service publishes HTTP and Bolt on **127.0.0.1 only**. Dashboard API calls
fixed parameterized read queries; database credentials never go to React.
Neo4j Browser is a local administrative console and can run writes when logged
in with the administrator account. This is not an Internet deployment or a
multi-user authorization setup.

## Useful Cypher queries

Schema:
```cypher
CALL db.schema.visualization();
```

Ownership example:
```cypher
MATCH p=(e:Entity)-[:OWNS]->(a:Account {dataset:'HI-Large'})-[:HELD_AT]->(b:Bank)
RETURN p LIMIT 50;
```

Transactions with their real endpoints:
```cypher
MATCH p=(a:Account {dataset:'HI-Large'})-[:TRANSFERRED_TO]->(b:Account)
RETURN p LIMIT 100;
```

Per-source counts (table view):
```cypher
MATCH (n) RETURN n.dataset AS dataset, labels(n)[0] AS kind, count(*) AS nodes
ORDER BY dataset, kind;
```

Source documentation:
- https://neo4j.com/docs/operations-manual/current/docker/operations/
- https://neo4j.com/docs/browser/operations/browser-url-parameters/
