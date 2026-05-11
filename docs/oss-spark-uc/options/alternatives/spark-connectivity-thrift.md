# Alternative: Spark Thrift Server (HiveServer2)

**Status:** Under evaluation — Recommended  
**Decision:** [spark-connectivity.md](../spark-connectivity.md)

---

## What it is

The Spark Thrift Server is a long-running HiveServer2-compatible service embedded inside a Spark cluster. It accepts JDBC/ODBC connections and SQL queries over TCP (default port 10000) using the same binary protocol as Apache Hive.

sqlit connects via a Python HiveServer2 driver (`pyhive` or `impyla`) using DB-API 2.0. The adapter maps directly to `CursorBasedAdapter`, the same base class used by most existing sqlit providers.

## How it works

1. The Spark container starts `sbin/start-thriftserver.sh` (or equivalent entrypoint).
2. sqlit opens a TCP socket to `host:10000` via the HiveServer2 driver.
3. SQL is sent as text; the Thrift server executes it via Spark SQL and returns rows.
4. Delta tables, Unity Catalog namespaces, and all Spark SQL extensions are transparent — the driver just relays SQL.

## Setup inside sqlit

```python
# adapter.py (CursorBasedAdapter)
from pyhive import hive

def connect(self, config):
    return hive.connect(
        host=config.tcp_endpoint.host,
        port=int(config.tcp_endpoint.port or 10000),
        username=config.tcp_endpoint.username,
        password=config.tcp_endpoint.password,
        auth="NOSASL",          # or LDAP / CUSTOM
        database=config.tcp_endpoint.database or "default",
    )
```

## Spark container configuration

The Thrift Server must be started. In `deltaio/delta-docker` it is started automatically. For other images, add:

```bash
$SPARK_HOME/sbin/start-thriftserver.sh \
  --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension \
  --conf spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
```

For Unity Catalog, add:

```bash
  --packages io.unitycatalog:unitycatalog-spark_2.12:0.2.0 \
  --conf spark.sql.catalog.unity=io.unitycatalog.spark.UCSingleCatalog \
  --conf spark.sql.catalog.unity.uri=http://unity-catalog:8080 \
  --conf spark.sql.catalog.unity.token=not-used
```

## Auth modes

| Mode | `auth=` value | Use case |
|---|---|---|
| No auth (local/test) | `NOSASL` | Docker test containers |
| Username/password | `LDAP` or `CUSTOM` | Managed clusters with auth |
| Kerberos | `KERBEROS` | Enterprise clusters |

## Databricks managed Spark via JDBC

Databricks exposes the same HiveServer2 protocol over HTTPS on port 443. The JDBC connection string Databricks provides translates directly to `pyhive` HTTP transport parameters:

```python
# pyhive connecting to Databricks (HTTP transport, SSL, token auth)
from pyhive import hive

conn = hive.connect(
    host="<server-hostname>.azuredatabricks.net",  # or .cloud.databricks.com / .gcp.databricks.com
    port=443,
    username="token",
    password="<personal-access-token>",
    auth="CUSTOM",
    configuration={
        "httpPath": "/sql/1.0/warehouses/<warehouse-id>",
    },
    transportMode="http",
    http_path="/sql/1.0/warehouses/<warehouse-id>",
    thrift_transport=None,  # pyhive builds HTTPS transport when kerberos_service_name is absent
)
```

For Databricks targets, `databricks-sql-connector` is simpler — it handles HTTPS transport and token auth without manual configuration:

```python
from databricks import sql

conn = sql.connect(
    server_hostname="<server-hostname>.azuredatabricks.net",
    http_path="/sql/1.0/warehouses/<warehouse-id>",
    access_token="<personal-access-token>",
)
```

Both return a DB-API 2.0 cursor and map to `CursorBasedAdapter` without changes.

## Known behavior

- The Thrift Server runs in the Spark driver JVM; it shares the SparkContext with any other running jobs.
- `SHOW DATABASES` returns schemas in the current catalog. For Unity Catalog, use `SHOW CATALOGS` to list catalogs.
- `USE catalog.schema` sets the default catalog and schema for the session.
- Column type metadata comes back as Hive type strings (`string`, `int`, `bigint`, etc.); the adapter must map these to sqlit's display types.
- On Databricks, `SHOW CATALOGS` returns Unity Catalog catalogs (the Databricks-managed UC, not OSS UC).
