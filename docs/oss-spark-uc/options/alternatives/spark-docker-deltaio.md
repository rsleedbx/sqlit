# Alternative: `deltaio/delta-docker` Image

**Status:** Decided — Chosen  
**Decision:** [spark-docker-image.md](../spark-docker-image.md)

---

## What it is

The official Delta Lake Docker image published by the Delta Lake project at `deltaio/delta-docker`. It ships with PySpark + Delta Lake pre-configured. The default entrypoint starts Jupyter Lab — **not** the Thrift Server. The compose setup below overrides the command to start the Thrift Server instead.

## Image details

| Property | Value |
|---|---|
| Image | `deltaio/delta-docker` |
| Tags | `latest`, `<delta-version>_<spark-version>` (e.g. `3.2.1_3.5.3`) |
| Default entrypoint | Jupyter Lab (port 8888) |
| Thrift Server port | 10000 (not started by default — must be launched via command override) |
| Delta jar | Pre-installed, version-matched to the image tag |
| UC connector jar | ✗ not included — downloaded at startup via `--packages` |
| Base | `apache/spark` |

---

## Compose: OSS Spark only (Delta, no UC)

```yaml
spark:
  image: deltaio/delta-docker:latest
  command: >
    bash -c "
    /opt/spark/sbin/start-thriftserver.sh
      --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension
      --conf spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
    && tail -f /opt/spark/logs/spark--HiveThriftServer2-*.out"
  ports:
    - "10000:10000"
    - "4040:4040"
  healthcheck:
    test: ["CMD", "bash", "-c", "nc -z localhost 10000"]
    interval: 10s
    timeout: 5s
    retries: 18
  profiles:
    - spark
```

---

## Compose: OSS Spark + OSS Unity Catalog

The UC server must be healthy before Spark starts, because the Thrift Server
connects to UC at startup to register the catalog.

```yaml
services:
  unity-catalog:
    image: unitycatalog/unitycatalog:latest
    ports:
      - "8080:8080"
    healthcheck:
      test: ["CMD", "curl", "-sf", "http://localhost:8080/api/1.0/unity-catalog/catalogs"]
      interval: 10s
      timeout: 5s
      retries: 30   # JVM + schema init can take up to 90s on first start
    profiles:
      - spark-uc

  spark:
    image: deltaio/delta-docker:latest
    depends_on:
      unity-catalog:
        condition: service_healthy
    command: >
      bash -c "
      /opt/spark/sbin/start-thriftserver.sh
        --packages io.unitycatalog:unitycatalog-spark_2.12:0.3.0
        --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension
        --conf spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
        --conf spark.sql.catalog.unity=io.unitycatalog.spark.UCSingleCatalog
        --conf spark.sql.catalog.unity.uri=http://unity-catalog:8080
        --conf spark.sql.catalog.unity.token=not-used
      && tail -f /opt/spark/logs/spark--HiveThriftServer2-*.out"
    ports:
      - "10000:10000"
      - "4040:4040"
    volumes:
      - spark-ivy-cache:/root/.ivy2   # caches the UC jar after first download
    healthcheck:
      test: ["CMD", "bash", "-c", "nc -z localhost 10000"]
      interval: 10s
      timeout: 5s
      retries: 30   # first start downloads the UC jar from Maven; allow extra time
    profiles:
      - spark-uc

volumes:
  spark-ivy-cache:
```

### Why `--packages` and the Ivy cache volume

`--packages io.unitycatalog:unitycatalog-spark_2.12:0.2.0` tells Spark to download
the UC connector from Maven Central at startup. On a cold container this adds ~30–60
seconds. The `spark-ivy-cache` volume persists the download so subsequent starts are
fast (seconds, not a network download).

### UC connector jar version pinning

The UC connector version must match the UC server image version. Both are `0.3.0`
in the snippets above. Update both together when upgrading.

| Component | Config location | Version field |
|---|---|---|
| UC server | `unitycatalog/unitycatalog:v<version>` | image tag |
| UC Spark connector | `--packages io.unitycatalog:unitycatalog-spark_2.12:<version>` | package version |

For Spark 4.0 / Delta 4.0 / UC 0.4.0, use the Scala 2.13 artifact:
`--packages io.unitycatalog:unitycatalog-spark_2.13:0.4.0`

---

## Startup sequence (spark-uc profile)

1. `unity-catalog` starts; JVM initializes, default catalog (`unity`) and schema (`default`) are created (~60–90s cold).
2. Healthcheck on `http://localhost:8080/api/1.0/unity-catalog/catalogs` passes.
3. `spark` starts; Thrift Server downloads the UC jar via Maven (~30–60s cold, then cached).
4. Thrift Server registers the `unity` catalog against the UC server.
5. Port 10000 becomes reachable; Spark healthcheck passes.
6. Tests connect via `pyhive` on port 10000.

---

## Verifying Thrift Server (OSS Spark only)

```python
from pyhive import hive

conn = hive.connect("localhost", port=10000, auth="NOSASL")
cur = conn.cursor()
cur.execute("SELECT 1")
print(cur.fetchone())  # (1,)
cur.execute("CREATE TABLE test (id INT) USING DELTA")
cur.execute("SHOW TABLES")
print(cur.fetchall())  # [('test',)]
```

## Verifying UC catalog is visible (spark-uc profile)

```python
from pyhive import hive

conn = hive.connect("localhost", port=10000, auth="NOSASL")
cur = conn.cursor()
cur.execute("SHOW CATALOGS")
catalogs = [row[0] for row in cur.fetchall()]
assert "unity" in catalogs, f"UC catalog not found: {catalogs}"

cur.execute("USE unity.default")
cur.execute("CREATE TABLE uc_test (id INT, name STRING) USING DELTA LOCATION 'file:/tmp/uc_test'")
cur.execute("INSERT INTO uc_test VALUES (1, 'alice')")
cur.execute("SELECT * FROM uc_test")
print(cur.fetchall())  # [(1, 'alice')]
```

## Known behavior

- The Thrift Server takes 20–30s (OSS) or 90–150s (OSS+UC, cold) before port 10000 opens. The healthcheck retries handle this.
- `SHOW DATABASES` shows schemas in the current catalog. `SHOW CATALOGS` is required to list catalogs.
- The UC server creates a `unity` catalog and `default` schema on first start. These are the defaults for the `SPARK_UNITY_CATALOG` provider.
- Delta extensions (`USING DELTA`, `DESCRIBE HISTORY`, `OPTIMIZE`, `VACUUM`) work on both profiles without additional configuration.
- The UC server persists catalog metadata in-memory by default; it resets on container restart unless a data volume is mounted.
