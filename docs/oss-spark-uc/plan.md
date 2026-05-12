****# OSS Spark + OSS Unity Catalog — Feature Plan

**Goal:** Add two new connection providers to sqlit:
1. `SPARK` — connects to an OSS Apache Spark cluster (with Delta Lake) via the Spark Thrift Server (HiveServer2, port 10000).
2. `SPARK_UNITY_CATALOG` — same transport, but targets a Spark session configured with the OSS Unity Catalog connector; exposes the 3-tier namespace (catalog.schema.table).

**Branch:** `osspsarkuc`  
**Tracker:** [tracker.md](tracker.md)  
**Chronology:** [chronology.md](chronology.md)

---

## Key facts

| Item | Value |
|---|---|
| Spark Thrift Server port | 10000 (HiveServer2 protocol) |
| Spark Connect port (alternative, not chosen) | 15002 |
| OSS UC minimum Spark version | 3.5.3 (UC 0.2–0.3); 4.1.x requires UC 0.4.1+ |
| OSS UC minimum Delta version | 3.2.1 |
| OSS UC minimum Java version | 17 |
| UC Spark connector package | `io.unitycatalog:unitycatalog-spark_2.13:<version>` (Scala 2.13 required for Spark 4.x) |
| Delta package | `io.delta:delta-spark_2.12:<version>` |
| UC server default port | 8080 |
| HiveServer2 Python driver candidates | `pyhive[hive]` or `impyla` (already in project) |
| Docker image — Spark+Delta | `deltaio/delta-docker` (official, pre-configured) |
| Docker image — UC server | `unitycatalog/unitycatalog` (official) |

## Provider structure (both providers)

Each provider follows the existing `sqlit/domains/connections/providers/<engine>/` pattern:

```
sqlit/domains/connections/providers/
├── spark/
│   ├── __init__.py
│   ├── provider.py   # ProviderSpec + register_provider
│   ├── schema.py     # ConnectionSchema fields
│   └── adapter.py    # CursorBasedAdapter via HiveServer2 driver
└── spark_unity_catalog/
    ├── __init__.py
    ├── provider.py
    ├── schema.py     # same as spark but catalog is required
    └── adapter.py    # subclass of SparkAdapter; 3-tier namespace introspection
```

## Open design decisions

See the options docs below. Each has a comparison table, a recommendation, and per-option deep dives.

| # | Decision | Options doc | Status |
|---|---|---|---|
| 1 | Spark connectivity (protocol + driver) | [options/spark-connectivity.md](options/spark-connectivity.md) | ✓ Option A — Thrift Server, `pyhive[hive]` |
| 2 | Docker Spark image | [options/spark-docker-image.md](options/spark-docker-image.md) | ✓ Option A — `deltaio/delta-docker` |
| 3 | UC sidecar strategy | [options/uc-sidecar.md](options/uc-sidecar.md) | ✓ Option A — two separate compose services |

## Phases

| Phase | Goal | End state | Status |
|---|---|---|---|
| 0 | Validate blockers | `pyhive` `SELECT 1` returns `(1,)` on port 10000; `SHOW CATALOGS` returns `unity` with both services up | pending |
| 1 | OSS Spark provider (`SPARK`) | `sqlit connections add spark` + `SELECT 1` succeeds; Delta table visible in schema browser | pending |
| 2 | OSS UC provider (`SPARK_UNITY_CATALOG`) | `SHOW CATALOGS` returns `unity`; UC table browsable and queryable via sqlit | pending |

### Phase 0 steps

> **Container runtime:** `docker` and `podman` are interchangeable throughout. Use whichever is installed. For `docker compose`, substitute `podman compose` or `podman-compose`. The pytest integration tests are fully container-runtime-agnostic — they check TCP ports only. The sqlit Docker auto-discovery feature uses `docker.from_env()` which respects `DOCKER_HOST`, so Podman's Docker-compatible socket works: `export DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock`.

| Step | Action | Blocker check |
|---|---|---|
| 0a | `docker/podman pull deltaio/delta-docker` — start with Thrift entrypoint override, confirm port 10000 opens | Thrift Server starts with command override |
| 0b | `pyhive[hive]` `SELECT 1` against port 10000 | `pyhive[hive]` speaks to Spark Thrift (not just Hive) |
| 0c | `docker/podman pull unitycatalog/unitycatalog` — confirm catalog API responds on port 8080 | UC server image exists and starts |
| 0d | `docker/podman compose up --profile spark-uc` — `SHOW CATALOGS` returns `unity` | Spark + UC sidecar bridge networking + `depends_on` ordering works |
