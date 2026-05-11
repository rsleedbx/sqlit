# Tracker — OSS Spark + OSS Unity Catalog

**Back to plan:** [plan.md](plan.md) · **Chronology:** [chronology.md](chronology.md)

---

## Design decisions

| # | Decision | Options doc | Status |
|---|---|---|---|
| 1 | Spark connectivity (protocol + driver) | [options/spark-connectivity.md](options/spark-connectivity.md) | **✓ Option A — Thrift Server, `pyhive[hive]`** |
| 2 | Docker Spark image | [options/spark-docker-image.md](options/spark-docker-image.md) | **✓ Option A — `deltaio/delta-docker`** |
| 3 | UC sidecar strategy | [options/uc-sidecar.md](options/uc-sidecar.md) | **✓ Option A — two separate compose services** |

## Phase 0 — Validate blockers

`docker` and `podman` are interchangeable for running containers. Substitute `podman compose` / `podman-compose` for `docker compose`. Pytest integration tests use `is_port_open()` (TCP socket) — fully container-runtime-agnostic; no Docker/Podman interaction at all. The sqlit Docker auto-discovery feature uses the **Docker Python SDK** (`docker>=7.0.0`, `docker.from_env()`) — no `docker` CLI binary required. It reads `DOCKER_HOST` and speaks the Docker REST API over a Unix socket; Podman's Docker-compatible socket works directly: `export DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock`. On Podman Desktop (macOS), the socket is often already registered at `/var/run/docker.sock`.

| Step | Action | Status | Result |
|---|---|---|---|
| 0a | `docker/podman pull deltaio/delta-docker` — start with Thrift entrypoint override, confirm port 10000 opens | pending | — |
| 0b | `pyhive[hive]` `SELECT 1` against port 10000 — confirm DB-API cursor works | pending | — |
| 0c | `docker/podman pull unitycatalog/unitycatalog` — confirm catalog API on port 8080 responds | pending | — |
| 0d | `docker/podman compose up --profile spark-uc` — `SHOW CATALOGS` returns `unity` | pending | — |

## Phase 1 — OSS Spark provider

| Step | Action | Status |
|---|---|---|
| 1a | Add `DatabaseType.SPARK` to enum + `DATABASE_TYPE_DISPLAY_ORDER` | pending |
| 1b | Add `sqlit/domains/connections/providers/spark/` (schema, adapter, provider) | pending |
| 1c | Add `spark = [...]` optional extra in `pyproject.toml` | pending |
| 1d | Add `spark` service to `infra/docker/docker-compose.test.yml` | pending |
| 1e | Add `tests/test_spark.py` integration tests | pending |

**End state:** `sqlit connections add spark --server localhost --port 10000` + `SELECT 1` returns a result.

## Phase 2 — OSS Spark + Unity Catalog provider

| Step | Action | Status |
|---|---|---|
| 2a | Add `DatabaseType.SPARK_UNITY_CATALOG` to enum + display order | pending |
| 2b | Add `sqlit/domains/connections/providers/spark_unity_catalog/` | pending |
| 2c | Add `unity-catalog` sidecar service + Spark-UC compose profile | pending |
| 2d | Add `tests/test_spark_unity_catalog.py` integration tests | pending |

**End state:** `SHOW CATALOGS` returns the UC catalog; `SELECT` from a UC Delta table returns rows.

## Active processes

_None._

## Resume commands

```bash
cd /Users/robert.lee/github/sqlit
git checkout osspsarkuc
```
