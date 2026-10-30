#!/bin/sh
set -eu
: "${AML_DATA_DIR:?Set AML_DATA_DIR to the absolute data/processed directory on the server}"
case "$AML_DATA_DIR" in /*) ;; *) echo 'AML_DATA_DIR must be absolute' >&2; exit 1;; esac
test -s "$AML_DATA_DIR/investigation_catalog/catalog.sqlite"
test -s "$AML_DATA_DIR/neo4j-metadata/verified.json"
test -s "$AML_DATA_DIR/neo4j-import/manifest.json"
if [ ! -f "$AML_DATA_DIR/neo4j-imported.json" ]; then
  if [ -d "$AML_DATA_DIR/neo4j-store/databases/neo4j" ]; then
    echo 'Existing store without a completed-import marker: inspect before retrying.' >&2
    exit 1
  fi
  mkdir -p "$AML_DATA_DIR/neo4j-store"
  docker run --rm --memory=5g --env HEAP_SIZE=1G \
    -v "$AML_DATA_DIR/neo4j-store:/data" \
    -v "$AML_DATA_DIR/neo4j-import:/import:ro" \
    neo4j:5.26-community@sha256:249a1ec6e3c52d82101a5ed33d6ed2b5ed5b0017b21a28c0bfebc335e87fb177 \
    neo4j-admin database import full neo4j --threads=4 --max-off-heap-memory=2G \
    --strict=true --bad-tolerance=0 \
    --nodes=Account=/import/accounts.csv --nodes=Entity=/import/entities.csv \
    --nodes=Bank=/import/banks.csv --relationships=OWNS=/import/owns.csv \
    --relationships=HELD_AT=/import/held_at.csv \
    --relationships=TRANSFERRED_TO=/import/transfers.csv
  cp "$AML_DATA_DIR/neo4j-import/manifest.json" "$AML_DATA_DIR/neo4j-imported.json"
fi
docker build -t money-mule-web:20261030 .
echo 'Server data and image prepared. Deploy deploy/coolify.compose.yml through Coolify.'
