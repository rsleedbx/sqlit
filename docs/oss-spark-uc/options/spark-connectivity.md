# Option: Spark Connectivity

**Decision:** How sqlit connects to the remote Spark SQL engine.  
**Status:** Under evaluation  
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

| | `pyhive[hive]` | `impyla` | `databricks-sql-connector` |
|---|---|---|---|
| Already in project | ✗ | ✓ | ✗ |
| OSS Spark Thrift (TCP) | ✓ | ✓ | ✗ (Databricks endpoints only) |
| Databricks JDBC (HTTPS) | ✓ with manual HTTP config | ✓ with manual HTTP config | ✓ purpose-built |
| Active maintenance | ✓ | ✓ | ✓ |
| Auth options | SASL, NOSASL, LDAP | SASL, NOSASL, LDAP, Kerberos | token, OAuth, U2M |
| DB-API 2.0 | ✓ | ✓ | ✓ |
| Recommended for OSS | **✓ Recommended** | — | — |
| Recommended for Databricks | — | — | **✓ Recommended** |

**Recommendation:** use `pyhive[hive]` for the `SPARK` and `SPARK_UNITY_CATALOG` providers (OSS targets). If a future `DATABRICKS_SPARK` provider is added, use `databricks-sql-connector` — it handles HTTPS transport, token auth, and the HTTP path without manual configuration.

---

## Alternatives

- [alternatives/spark-connectivity-thrift.md](alternatives/spark-connectivity-thrift.md) — Option A detail
- [alternatives/spark-connectivity-connect.md](alternatives/spark-connectivity-connect.md) — Option B detail
