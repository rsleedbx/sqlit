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
| OSS UC minimum Spark version | 3.5.3 |
| OSS UC minimum Delta version | 3.2.1 |
| OSS UC minimum Java version | 17 |
| UC Spark connector package | `io.unitycatalog:unitycatalog-spark_2.12:<version>` |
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

| Phase | Goal | Status |
|---|---|---|
| 0 | Validate blockers — confirm Docker images, impyla/pyhive→Spark connectivity | pending |
| 1 | OSS Spark provider (`SPARK`, Delta SQL via Thrift) | pending |
| 2 | OSS UC provider (`SPARK_UNITY_CATALOG`, 3-tier namespace) | pending |
