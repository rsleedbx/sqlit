# Option: Spark Connectivity

**Decision:** How sqlit connects to the remote Spark SQL engine.  
**Status:** Under evaluation  
**See also:** [plan.md](../plan.md)

---

## Comparison

| | Option A — Thrift Server | Option B — Spark Connect |
|---|---|---|
| Protocol | HiveServer2 (TCP, port 10000) | gRPC (port 15002) |
| Spark version requirement | 1.x+ | 3.4+ |
| OSS UC compatibility | ✓ (UC-configured Spark exposes Thrift) | ✓ first-class (Spark 3.5.3+) |
| Python driver | `pyhive[hive]` or `impyla` | `pyspark>=3.4` |
| Driver already in project | `impyla` — ✓ yes | — ✗ no |
| New dep install size | ~2 MB | ~400 MB (full PySpark) |
| Driver is DB-API 2.0 | ✓ maps to `CursorBasedAdapter` | ✗ custom client; requires wrapper |
| Delta SQL support | ✓ via Thrift (`CREATE TABLE USING DELTA`) | ✓ native |
| Container config needed | Enable Thrift server (default in most images) | Requires `--conf spark.plugins=org.apache.spark.sql.connect.SparkConnectPlugin` |
| Recommended | **✓ Recommended** | — |

**Recommended: Option A.** `impyla` is already a project dependency, the dep footprint is minimal, and HiveServer2 is the default SQL interface in every major Spark Docker image. Option B is preferable only if Spark Connect's native gRPC features (streaming, Arrow-based transport) are required.

### Driver sub-decision (applies to Option A only)

| | `pyhive[hive]` | `impyla` |
|---|---|---|
| Already in project | ✗ | ✓ |
| Spark Thrift compatibility | ✓ well-documented | ✓ works (HiveServer2 protocol) |
| Active maintenance | ✓ | ✓ |
| Auth options | SASL, NOSASL, LDAP | SASL, NOSASL, LDAP, Kerberos |
| Recommended | **✓ Recommended** | — |

**Recommended: `pyhive[hive]`.** Although `impyla` is already in the project, `pyhive` has cleaner documentation for plain Spark Thrift usage and avoids coupling the new Spark provider to Impala-specific behavior. The dep is small and the two packages are interchangeable at the protocol level.

---

## Alternatives

- [alternatives/spark-connectivity-thrift.md](alternatives/spark-connectivity-thrift.md) — Option A detail
- [alternatives/spark-connectivity-connect.md](alternatives/spark-connectivity-connect.md) — Option B detail
