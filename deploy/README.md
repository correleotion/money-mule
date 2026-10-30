# Coolify / homelab deployment

Status: image and data package verified locally; **not deployed remotely**.
SSH to configured homelab (100.112.153.4:22) and Tailscale ping timed out.
Do not describe this configuration as an existing Coolify resource.

## Prepared artifacts

- `Dockerfile`: builds React and runs the read-only investigation API as uid10001.
- `deploy/coolify.compose.yml`: Coolify Service stack, web plus persistent Neo4j.
- `data/processed/homelab-deploy/money-mule-coolify-20261030.tar.gz`: allowlisted
  source/configuration, full SQLite inventory and portable Neo4j import CSVs.
  No raw source files, held-out test artifacts, passwords or live database store.
- Bundle SHA256: `b2afa825bfc80125a5b8cffcce7be221c8cb66fe91125caf2c2406b89a8b7a4c`.

## On the target server once reachable

1. Inventory existing Coolify resources, available disk/RAM and CPU architecture.
   Allow roughly 10GB free disk for unpacked data, Neo4j store, build and images;
   importer has a5GB memory limit, running graph4GB and web1GB.
2. Transfer the bundle and checksum through SSH. Verify checksum, then extract
   to a new dedicated directory, for example `~/money-mule`.
3. Set `AML_DATA_DIR` to the absolute path of its `data/processed` directory and
   run `sh deploy/prepare-server.sh` from the extracted project root. It builds
   the image on the server architecture and imports strictly into a fresh store;
   it refuses to overwrite an existing incomplete store.
4. Create a Coolify **Service / Docker Compose** resource with
   `deploy/coolify.compose.yml`. Set `AML_DATA_DIR` to the same path. Coolify
   generates `SERVICE_PASSWORD_NEO4J`; both services use the same value. Keep
   that password for all redeploys of the persistent store. Do not copy the
   laptop's database credentials.
5. Set `AML_BIND_IP` to the target server's Tailscale interface IP after checking
   it on that server. Default127.0.0.1 allows SSH-tunnel access only. No public
   domain is assumed. Neo4j7474/7687 remain internal to the service network;
   the dashboard's administrative Browser link is hidden in this deployment.
6. Deploy through Coolify. Run `docker exec <web-container> python -m deploy.verify_kg`
   once after first deployment to create identity indexes and verify all counts.
   Then verify HTTP health, catalog, KG preview for all three datasets, the
   registry, and a selected-account network. Confirm the rendered page remotely.

Current React routes use the saved catalog and Neo4j only; the deployment image
contains their minimal dependencies and does not include the Streamlit/model
training environment or raw-ledger legacy endpoint artifacts.

## Updates and rollback

The service uses a locally built image (`pull_policy: never`), not a GitHub
push. Rebuild on the target before redeploying through Coolify. Keep the old
image under a distinct tag for rollback. Persistent catalog mounts are read-only;
Neo4j data is separate from the image. Never replace a live Neo4j store with a
copied laptop store; use the portable import on an empty target.

Container configuration:
- `HOST` / `PORT`: bind the Python server (local default remains127.0.0.1).
- `NEO4J_HTTP_URL`: server-side graph endpoint, `http://neo4j:7474` in Compose.
- `NEO4J_AUTH`: environment credential; local file fallback still supported.
- `NEO4J_BROWSER_URL`: optional user-facing admin link; empty hides the link.
