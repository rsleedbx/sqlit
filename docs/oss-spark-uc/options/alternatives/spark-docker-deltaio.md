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
| Tags | `latest`, `<delta-version>_<spark-version>` |
| Default **entrypoint** | `bash startup.sh` — starts Jupyter Lab on port 8888 |
| Spark version (`latest` as of 2026-05) | **4.1.1** |
| Delta version (`latest` as of 2026-05) | **4.0.1**, Scala **2.13** |
| Ivy cache path inside container | `/home/NBuser/.ivy2.5.2/` |
| Delta jars in image | ✗ **not pre-cached** — downloaded from Maven at startup |
| UC connector jar | ✗ not included — downloaded at startup via `--packages` |
| Maven Central access (Podman VM) | ✗ blocked — use Databricks Maven proxy via `--repositories` |
| Base | `apache/spark` |
| `nc` available for healthcheck | ✗ not installed — use `bash -c "echo > /dev/tcp/localhost/10000"` |

### Entrypoint override (required)

The image's ENTRYPOINT is `bash startup.sh` — passing `command:` in compose sends arguments to `startup.sh`, not a new shell. Must override with `entrypoint: bash` and pass the script via `command: ["-c", "..."]`.

---

## Compose: OSS Spark only (Delta, no UC)

```yaml
spark:
  image: deltaio/delta-docker:latest
  entrypoint: bash        # overrides "bash startup.sh" — required
  command:
    - -c
    - |
      mkdir -p /tmp/spark-logs &&
      source $HOME/.cargo/env 2>/dev/null;
      /opt/spark/sbin/start-thriftserver.sh
        --repositories https://maven-proxy.dev.databricks.com
        --packages "io.delta:delta-spark_2.13:4.0.1"
        --conf "spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension"
        --conf "spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog"
        --hiveconf "hive.server2.thrift.port=10000"
        --hiveconf "hive.server2.thrift.bind.host=0.0.0.0"
      && tail -f /tmp/spark-logs/*
  environment:
    SPARK_LOG_DIR: /tmp/spark-logs
  ports:
    - "10000:10000"
    - "4040:4040"
  volumes:
    - spark-ivy-cache:/home/NBuser/.ivy2.5.2  # caches jars after first download
  healthcheck:
    test: ["CMD", "bash", "-c", "echo > /dev/tcp/localhost/10000"]
    interval: 15s
    timeout: 5s
    retries: 20   # Thrift Server ready ~90s cold (Delta jar download via proxy)
  profiles:
    - spark

volumes:
  spark-ivy-cache:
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
      test: ["CMD", "wget", "-qO-", "http://localhost:8080/api/2.1/unity-catalog/catalogs"]
      interval: 10s
      timeout: 5s
      retries: 30   # JVM + schema init can take up to 90s on first start
    profiles:
      - spark-uc

  # Runs as root so the startup script can copy downloaded jars into
  # $SPARK_HOME/jars/ — required because Spark 4.x Thrift Server worker threads
  # do not inherit the --packages classloader.
  spark:
    image: deltaio/delta-docker:latest
    user: root
    entrypoint: bash
    depends_on:
      unity-catalog:
        condition: service_healthy
    command:
      - -c
      - |
        set -e
        mkdir -p /tmp/spark-logs

        /opt/spark/bin/spark-submit \
          --repositories https://maven-proxy.dev.databricks.com \
          --packages "io.delta:delta-spark_2.13:4.0.1,io.unitycatalog:unitycatalog-spark_2.13:0.4.1,org.slf4j:slf4j-api:2.0.17" \
          --master local[1] \
          /opt/spark/work-dir/rs/examples/read_delta_table.rs 2>/dev/null || true

        IVY=/home/NBuser/.ivy2.5.2/jars
        cp ${IVY}/io.delta_delta-spark_2.13-*.jar /opt/spark/jars/ 2>/dev/null || true
        cp ${IVY}/io.delta_delta-storage-*.jar /opt/spark/jars/ 2>/dev/null || true
        cp ${IVY}/io.unitycatalog_unitycatalog-spark_2.13-*.jar /opt/spark/jars/ 2>/dev/null || true
        cp ${IVY}/io.unitycatalog_unitycatalog-client-*.jar /opt/spark/jars/ 2>/dev/null || true

        source /home/NBuser/.cargo/env 2>/dev/null
        /opt/spark/sbin/start-thriftserver.sh \
          --conf "spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension" \
          --conf "spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog" \
          --conf "spark.sql.catalog.unity=io.unitycatalog.spark.UCSingleCatalog" \
          --conf "spark.sql.catalog.unity.uri=http://unity-catalog:8080" \
          --conf "spark.sql.catalog.unity.token=not-used" \
          --conf "spark.sql.catalog.unity.type=static" \
          --hiveconf "hive.server2.thrift.port=10000" \
          --hiveconf "hive.server2.thrift.bind.host=0.0.0.0"
        tail -f /tmp/spark-logs/*
    environment:
      SPARK_LOG_DIR: /tmp/spark-logs
    ports:
      - "10001:10000"
      - "4041:4040"
    volumes:
      - spark-uc-ivy-cache:/home/NBuser/.ivy2.5.2
    healthcheck:
      test: ["CMD", "bash", "-c", "echo > /dev/tcp/localhost/10000"]
      interval: 15s
      timeout: 5s
      retries: 30
      start_period: 180s      # cold: jar download via proxy + jar copy + UC registration
    profiles:
      - spark-uc

volumes:
  spark-uc-ivy-cache:
```

### Why `user: root` and the two-step jar setup

Spark 4.x Thrift Server creates a thread pool for connections. These threads use the JVM system classloader — they do not inherit the `--packages` classloader. Catalog plugin classes (`DeltaCatalog`, `UCSingleCatalog`) that arrive only via `--packages` are not visible to those threads, causing `ClassNotFoundException` at session open.

The fix: run the container as `root` so the startup script can copy downloaded jars directly into `$SPARK_HOME/jars/` (owned by the `spark` user in the image). Jars in `$SPARK_HOME/jars/` appear in the JVM `-cp` at process start and are visible to all threads.

`SPARK_CLASSPATH` env var is deprecated in Spark 4.x and is not read by `bin/spark-class`; do not use it.

### Why `spark_catalog` stays as `DeltaCatalog`

`spark_catalog` is the default V2 session catalog. Spark loads it eagerly at every Thrift session open. If it is mapped to `UCSingleCatalog`, that class is looked up on the system classloader at session creation — failing if the jar was not in place at JVM start. With `DeltaCatalog` (pre-installed) as `spark_catalog` and `UCSingleCatalog` registered only for the named `unity` catalog, the UC class is loaded lazily on first `USE unity` access, by which time the jar is in `$SPARK_HOME/jars/`.

### Why `--packages` and the Ivy cache volume

Delta and UC jars are not pre-cached in the image. `--repositories https://maven-proxy.dev.databricks.com` redirects Maven resolution to the Databricks proxy (Maven Central is not accessible from the Podman VM). The `spark-uc-ivy-cache` volume persists the cache so warm starts skip the download.

### UC connector jar version pinning

The Spark image ships with Spark **4.1.1** and Delta **4.0.1** (Scala **2.13**). The UC Spark connector must use the matching Scala 2.13 artifact. Both the UC server and connector should be pinned to the same UC version.

| Component | Config location | Artifact |
|---|---|---|
| UC server | `unitycatalog/unitycatalog:<tag>` | image tag |
| UC Spark connector | `--packages io.unitycatalog:unitycatalog-spark_2.13:<version>` | Scala 2.13, UC 0.4.1+ |

UC 0.3.0 and earlier used Scala 2.12 artifacts. UC 0.4.0+ supports Scala 2.13. Since the image ships with Spark 4.1.1 and Scala 2.13, UC 0.4.1+ is required.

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

# auth='NONE' — Spark Thrift Server uses SASL/ANONYMOUS by default.
# auth='NOSASL' will fail with "TSaslNegotiationException: Invalid status -128".
conn = hive.connect("localhost", port=10000, auth="NONE")
cur = conn.cursor()
cur.execute("SELECT 1")
print(cur.fetchone())  # (1,)
cur.execute("SHOW DATABASES")
print(cur.fetchall())  # [('default',)]
```

## Verifying UC catalog is visible (spark-uc profile)

```python
from pyhive import hive

conn = hive.connect("localhost", port=10000, auth="NONE")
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
- `spark.sql.catalog.unity.type=static` prevents Spark 4.x from raising `ApiException: Catalog not found: spark_catalog` when the Thrift Server's metadata introspection touches the default catalog.
- Do not add `io.delta:delta-spark_2.13` to `--packages` in the spark-uc profile — it creates a duplicate-jar conflict. The Delta-only profile still includes it explicitly as a version pin.
