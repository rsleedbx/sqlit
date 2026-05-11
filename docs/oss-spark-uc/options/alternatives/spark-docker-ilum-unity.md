# Alternative: `ilum/spark:3.5.7-unity` Image

**Status:** Under evaluation — not chosen (UC connector version lag)  
**Decision:** [spark-docker-image.md](../spark-docker-image.md)

---

## What it is

A community Spark image from Ilum (`ilum.cloud`) with the Unity Catalog Spark connector jar pre-installed. It extends the official Apache Spark image with Delta Lake, cloud connectors, Kyuubi SQL gateway, and OpenLineage.

The `-unity` variant adds the `unitycatalog-spark` connector jar so the `--packages` Maven download step at container startup is not needed.

**The UC server is not included.** `unitycatalog/unitycatalog` still runs as a separate sidecar service. `ilum/spark:3.5.7-unity` only eliminates the connector jar download.

## Image details

| Property | Value |
|---|---|
| Image | `ilum/spark:3.5.7-unity` |
| Spark | 3.5.7 |
| Scala | 2.12 |
| Java | 17 |
| Delta Lake | 3.3.2 |
| UC connector jar (pre-installed) | `unitycatalog-spark_2.12:0.2.1` |
| UC server included | ✗ — still needs `unitycatalog/unitycatalog` sidecar |
| Thrift Server | ✓ available via `start-thriftserver.sh` (same override as deltaio) |
| Spark Connect | ✓ port 15002 |

## Advantage over `deltaio/delta-docker`

`ilum/spark:3.5.7-unity` eliminates the Maven download at Spark startup. With `deltaio/delta-docker`, the first cold start must download the UC connector jar (~30–60s). With `ilum/spark:3.5.7-unity` the jar is already present.

| | `deltaio/delta-docker` + `--packages` | `ilum/spark:3.5.7-unity` |
|---|---|---|
| UC connector source | Maven Central at startup | Pre-installed in image |
| Cold start time (Spark) | ~90–150s (jar download + JVM) | ~30–60s (JVM only) |
| Internet required at startup | ✓ yes (Maven) | ✗ no |
| Ivy cache volume needed | ✓ yes | ✗ no |
| UC connector version | pinned in `--packages` arg | fixed at 0.2.1 in image |

## Why not chosen

The pre-installed UC connector is version `0.2.1`. UC 0.3.0 and 0.4.0 have been released (0.4.0 in February 2026 with Spark 4.0 + Delta 4.0 support). Keeping the connector version current requires waiting for Ilum to publish a new `-unity` tag.

With `deltaio/delta-docker` + `--packages`, the UC connector version is a one-line change in the compose file, independent of the image release cycle.

## When to reconsider

- If CI startup time is a bottleneck and the cold-start Maven download becomes unacceptable.
- If Ilum publishes a `-unity` tag tracking the latest UC release promptly.

## Compose snippet (for reference)

```yaml
services:
  unity-catalog:
    image: unitycatalog/unitycatalog:v0.2.1
    ports:
      - "8080:8080"
    healthcheck:
      test: ["CMD", "curl", "-sf", "http://localhost:8080/api/1.0/unity-catalog/catalogs"]
      interval: 10s
      retries: 30

  spark:
    image: ilum/spark:3.5.7-unity
    depends_on:
      unity-catalog:
        condition: service_healthy
    command: >
      bash -c "
      /opt/spark/sbin/start-thriftserver.sh
        --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension
        --conf spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
        --conf spark.sql.catalog.unity=io.unitycatalog.spark.UCSingleCatalog
        --conf spark.sql.catalog.unity.uri=http://unity-catalog:8080
        --conf spark.sql.catalog.unity.token=not-used
      && tail -f /opt/spark/logs/spark--HiveThriftServer2-*.out"
    ports:
      - "10000:10000"
```

No `--packages` flag needed — the UC jar is already in the image.
