# Option: Spark Connectivity

**Decision:** How sqlit connects to the remote Spark SQL engine.  
**Status:** Decided — Option A (Thrift Server / HiveServer2) with `pyhive[hive]`  
**See also:** [plan.md](../plan.md)

---

## Comparison

| | Option A — Thrift Server | Option B — Spark Connect |
|---|---|---|
| Protocol | HiveServer2 (TCP port 10000 or HTTPS port 443) | gRPC (port 15002) |
| Spark version requirement | 1.x+ | 3.4+ |
| OSS Spark + Delta | ✓ | ✓ |
| OSS UC compatibility | ✓ (UC-configured Spark exposes Thrift) | ✓ first-class (Spark 3.5.3+) |
| **Databricks managed Spark (JDBC)** | **✓ same protocol — HiveServer2 over HTTPS** | ✗ not exposed by Databricks |
| Python driver | `pyhive[hive]`, `impyla`, or `databricks-sql-connector` | `pyspark>=3.4` |
| Driver already in project | `impyla` — ✓ yes | — ✗ no |
| New dep install size | ~2–5 MB | ~400 MB (full PySpark) |
| Driver is DB-API 2.0 | ✓ maps to `CursorBasedAdapter` | ✗ custom client; requires wrapper |
| Delta SQL support | ✓ via Thrift (`CREATE TABLE USING DELTA`) | ✓ native |
| Container config needed | Enable Thrift server (default in most images) | Requires `--conf spark.plugins=org.apache.spark.sql.connect.SparkConnectPlugin` |
| Recommended | **✓ Recommended** | — |

**Recommended: Option A.** Covers OSS Spark, OSS Spark + UC, and Databricks managed Spark within a single adapter. The Databricks JDBC connection string is HiveServer2 over HTTPS — the same protocol as the OSS Thrift Server with HTTP transport mode and SSL. Option B is not exposed by Databricks and would not cover the Databricks use case.

### Databricks JDBC connection string anatomy

The JDBC string Databricks provides maps directly to HiveServer2 HTTP transport parameters:

```
jdbc:spark://<server-hostname>:443/default;
  transportMode=http;
  ssl=1;
  httpPath=/sql/1.0/warehouses/<warehouse-id>;
  AuthMech=3;
  UID=token;
  PWD=<personal-access-token>
```

| JDBC field | sqlit schema field |
|---|---|
| `<server-hostname>` | `host` |
| `443` | `port` |
| `httpPath` | `http_path` (advanced field) |
| `PWD` | `password` (token) |
| `ssl=1` + `transportMode=http` | fixed in adapter for Databricks variant |

### Driver sub-decision (applies to Option A only)

`pyhive[hive]` speaks HiveServer2 regardless of transport — TCP for OSS targets, HTTPS with HTTP transport for Databricks. It is the common driver across all three targets.

| | `pyhive[hive]` | `impyla` | `databricks-sql-connector` |
|---|---|---|---|
| Already in project | ✗ | ✓ | ✗ |
| OSS Spark Thrift (TCP, port 10000) | ✓ | ✓ | ✗ |
| OSS Unity Catalog | ✓ | ✓ | ✗ |
| Databricks managed Spark (HTTPS, port 443) | ✓ | ✓ | ✓ |
| Single driver across all three targets | **✓** | ✓ | ✗ |
| Active maintenance | ✓ | ✓ | ✓ |
| Auth: NOSASL / LDAP / token | ✓ | ✓ | token, OAuth only |
| DB-API 2.0 | ✓ | ✓ | ✓ |
| **Recommended** | **✓** | — | — |

**Recommended: `pyhive[hive]`** — one driver covers OSS Spark (TCP), OSS UC (TCP), and Databricks (HTTPS + HTTP transport). Only the schema fields differ per target: OSS uses `port=10000` + `auth=NOSASL`; Databricks uses `port=443` + `transportMode=http` + `http_path` + `auth=CUSTOM` + token. A single `SparkAdapter` handles all three by reading those fields from the connection config.

`databricks-sql-connector` is Databricks-infrastructure-only — it cannot connect to OSS Spark or OSS UC — and adds no capability that `pyhive` does not already cover for the Databricks case.

---

## Alternatives

- [alternatives/spark-connectivity-thrift.md](alternatives/spark-connectivity-thrift.md) — Option A detail
- [alternatives/spark-connectivity-connect.md](alternatives/spark-connectivity-connect.md) — Option B detail
