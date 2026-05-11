# Alternative: `bitnami/spark` Image

**Status:** Under evaluation — not recommended (Delta jars not pre-installed)  
**Decision:** [spark-docker-image.md](../spark-docker-image.md)

---

## What it is

A general-purpose Apache Spark image maintained by Bitnami. Supports single-node and multi-node (master + worker) topologies via `SPARK_MODE` environment variable.

## Image details

| Property | Value |
|---|---|
| Image | `bitnami/spark` |
| Tags | `latest`, `<spark-version>` (e.g. `3.5.3`) |
| Thrift Server port | 10000 (must be manually started) |
| Delta jar | ✗ not included — must be added |
| Base | Debian |

## Why not recommended

Delta Lake jars are not pre-installed. Adding them requires either:
1. A volume-mounted `spark-defaults.conf` that sets `spark.jars.packages=io.delta:delta-spark_2.12:<version>`, which triggers a Maven download at container startup (requires internet access in CI).
2. A custom `Dockerfile` that pre-downloads the jars (adds a build step and version pinning complexity).

The `deltaio/delta-docker` image eliminates both problems.

## When to reconsider

- If the tests need a multi-node Spark topology (master + workers) — `bitnami/spark` supports this cleanly via `SPARK_MODE=worker` and `SPARK_MASTER_URL`.
- If the Delta image becomes unmaintained or version-lagged.

## Compose snippet (for reference)

```yaml
spark:
  image: bitnami/spark:3.5.3
  environment:
    - SPARK_MODE=master
  ports:
    - "10000:10000"
    - "8080:8080"   # Spark master UI
  volumes:
    - ./spark-defaults.conf:/opt/bitnami/spark/conf/spark-defaults.conf
```

`spark-defaults.conf` would need:

```
spark.jars.packages=io.delta:delta-spark_2.12:3.2.1
spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension
spark.sql.catalog.spark_catalog=org.apache.spark.sql.delta.catalog.DeltaCatalog
```
