# Alternative: `deltaio/delta-docker` Image

**Status:** Under evaluation — Recommended  
**Decision:** [spark-docker-image.md](../spark-docker-image.md)

---

## What it is

The official Delta Lake Docker image published by the Delta Lake project at `deltaio/delta-docker`. It ships with a pre-configured PySpark + Delta Lake environment and starts a Jupyter notebook server and the Spark Thrift Server by default.

## Image details

| Property | Value |
|---|---|
| Image | `deltaio/delta-docker` |
| Tags | `latest`, `<delta-version>_<spark-version>` (e.g. `3.2.1_3.5.3`) |
| Thrift Server port | 10000 |
| Jupyter port | 8888 |
| Delta jar | Pre-installed, version-matched to the image tag |
| Base | `apache/spark` |

## Compose snippet

```yaml
spark:
  image: deltaio/delta-docker:latest
  ports:
    - "10000:10000"   # Thrift Server
    - "4040:4040"     # Spark UI
  environment:
    - DELTA_PACKAGE_VERSION=3.2.1
  healthcheck:
    test: ["CMD", "nc", "-z", "localhost", "10000"]
    interval: 10s
    timeout: 5s
    retries: 12
```

## Adding Unity Catalog connector jars

The UC connector is not pre-installed. Inject via Spark submit args in the entrypoint or via `spark-defaults.conf`:

```bash
spark.jars.packages=io.unitycatalog:unitycatalog-spark_2.12:0.2.0
spark.sql.catalog.unity=io.unitycatalog.spark.UCSingleCatalog
spark.sql.catalog.unity.uri=http://unity-catalog:8080
spark.sql.catalog.unity.token=not-used
```

## Verifying the Thrift Server is up

```bash
# From the host after `docker compose up`
python3 -c "
from pyhive import hive
conn = hive.connect('localhost', port=10000, auth='NOSASL')
cur = conn.cursor()
cur.execute('SELECT 1')
print(cur.fetchone())
"
# Expected: (1,)
```

## Known behavior

- The Thrift Server process may take 20–30 seconds to become available after the container starts; the healthcheck handles this.
- `SHOW DATABASES` returns `default` on a fresh image.
- Delta extensions (`USING DELTA`, `DESCRIBE HISTORY`, etc.) work without additional configuration.
