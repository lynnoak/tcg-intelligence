# Local MongoDB deployment

## Dedicated Compose resources

Project `tcg-intelligence` runs the `mongodb` service in `tcg-mongodb`. The host endpoint is `127.0.0.1:27018`, mapped to container port `27017`. The Compose-owned volume `tcg_mongodb_data` is mounted at `/data/db` on the dedicated bridge network. The official image also declares an anonymous `/data/configdb` volume. The standalone service's verified data resides on the named volume.

The `mongo:8.0` release-series tag allows newer patch releases. Use a reviewed digest when identical image bytes are needed. Phase 0.2.2b.3.0 reused local MongoDB 8.0.34 and recorded the image as `sha256:b9924c330a8bbc5800fe9c69f04a84e221eca7b28fd049a0354147d9908fa142`.

The local server uses no MongoDB authentication. Loopback binding limits host-network exposure, while other local processes and containers attached to the MongoDB network may still access it. Use this configuration for private local development. Shared and production environments require authentication, restricted network access, and secure transport.

## Connection settings

Copy `.env.example` to an ignored `.env` when absent. Existing local credentials and configuration should be preserved. Process environment values take precedence. `MONGO_PORT` controls Compose only. When changing the local host port, update the local URI to match. External URIs are independent of the Compose port.

| Execution environment | `MONGODB_URI` | `MONGODB_DATABASE` |
| --- | --- | --- |
| Host Python | `mongodb://127.0.0.1:27018/` | `tcg_intelligence` |
| Future app container on the Compose network | `mongodb://mongodb:27017/` | `tcg_intelligence` |
| Future Atlas deployment | `mongodb+srv://<username>:<password>@<cluster-host>/` | `tcg_intelligence` |

`MONGODB_APP_NAME` defaults to `tcg-intelligence`. `MONGODB_CONNECT_TIMEOUT_MS` and `MONGODB_SERVER_SELECTION_TIMEOUT_MS` default to 5,000 milliseconds. Settings mask the URI and scripts report safe failure categories. For Atlas use a least-privilege database user, TLS with certificate validation, restricted network access, percent-encoded credentials, and deployment-managed secrets. Atlas-style settings were exercised offline. Cloud connectivity, DNS, authentication and permissions require deployment-specific validation.

## Setup and daily operations

Run the [Quick Start](../dashboard.md#initialize-an-empty-demonstration-environment) after checking the project name, container name, host port, volume and network for conflicts. `check_database.py` pings, reads server version where permitted, and reports initialization without creating collections. `initialize_database.py` inserts the stable metadata document if absent and rejects conflicting values. `check_mongodb.py` verifies synthetic CRUD, removes its temporary document, and updates one stable verification document.

The two write scripts require the intended database and a plain loopback URI. They verify the running container's Compose project and service labels, loopback binding, health and named volume. They also compare the MongoDB process identity obtained inside the container with the identity reached through PyMongo. They fail closed for an external or unexpected deployment. The general connection module and read-only health script can use separately authorized targets.

```powershell
docker compose up -d mongodb
docker compose ps
docker compose logs mongodb
docker compose stop mongodb
docker compose start mongodb
docker compose restart mongodb
```

Stopping keeps the container and data. Removing the service container with `docker compose rm -f mongodb` after stopping it keeps the named volume. Deleting the volume deletes stored data. Avoid volume-removal commands, including `docker compose down -v`, during routine development. Docker database files and local exports remain outside Git. The repository ignores standard `dump/` and `mongodb-export/` directories.

## Persistence verification

Verify Compose project ownership, its service ID, the named volume mount, and network membership. Read the metadata and verification documents and record their values before stopping the service. Remove only the MongoDB service container, then start it with a bounded health wait.

```powershell
docker compose stop mongodb
docker compose rm -f mongodb
docker compose up -d --wait --wait-timeout 90 mongodb
```

Compare container IDs, named volume identity, and both documents before running another smoke test. During phase validation the container changed from `de55efd05b31` to `c927305982f2`. The same named volume remained at `/data/db`. The unchanged metadata timestamp was `2026-12-11T11:03:09.484Z` and the unchanged verification run was `1684aa99a46d41ba834eb19a9eb2f67a` with timestamp `2026-12-11T11:03:34.098Z`. The smoke-test collection held exactly one document after two successful runs. The recreated service passed its health check and the Python read-only check.

## MongoDB Compass

Open Compass and save a connection named **TCG Intelligence — Local** with URI `mongodb://127.0.0.1:27018/`. Open the programmatically initialized `tcg_intelligence` database. It contains `project_metadata` and `_connection_test`. In `_connection_test`, apply the following filter and inspect the verification document.

```json
{"_id": "mongodb_connectivity_verified"}
```

The developer confirmed Compass verification after the infrastructure phase. The document was also read back successfully using the database tooling.

Phase 0.2.2b.3.3 adds guarded `initialize_business_schema.py` and read-only `verify_database.py`. Both require the initialized local project target. Initialize the schema after the Quick Start, then inspect validators and indexes in Compass. A separate `validate_synthetic_ingestion.py --apply` run creates a fresh synthetic database on the same server. Real H1 records remain offline pending retention permission. Atlas is a future deployment target and the phase scripts continue to require loopback Compose. [Validation and Compass filters](database_validation.md)
