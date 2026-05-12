# Alternative: Two Separate Compose Services

**Status:** Under evaluation — Recommended  
**Decision:** [uc-sidecar.md](../uc-sidecar.md)

---

## What it is

Two independent Docker Compose services: one for Spark (`deltaio/delta-docker`) and one for the OSS Unity Catalog server (`unitycatalog/unitycatalog`). Spark is configured at startup to point its UC connector at the sidecar.

## Container runtime

`docker compose` and `podman-compose` are interchangeable for this setup. The compose file is standard and works with either runtime. On Podman, use `podman-compose` (the Python tool) — **not** `podman compose` (the built-in Podman subcommand), which misdetects `docker-compose` as v1 on macOS and silently drops `--profile`:

```bash
podman-compose --profile spark-uc up
```

For sqlit's Docker auto-discovery feature (connection picker), Podman's Docker-compatible socket must be exposed:
```bash
export DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock
```

The pytest integration tests themselves are container-runtime-agnostic — they use `is_port_open()` (TCP socket check) and skip if the port is closed, regardless of what started the container.

## Compose snippet

```yaml
services:
  unity-catalog:
    image: unitycatalog/unitycatalog:latest
    ports:
      - "8080:8080"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8080/api/1.0/unity-catalog/catalogs"]
      interval: 10s
      timeout: 5s
      retries: 18    # UC server can take ~90s on first start (JVM + schema init)

  spark:
    image: deltaio/delta-docker:latest
    depends_on:
      unity-catalog:
        condition: service_healthy
    ports:
      - "10000:10000"
      - "4040:4040"
    environment:
      - |
        SPARK_SUBMIT_OPTS=
        --packages io.unitycatalog:unitycatalog-spark_2.12:0.2.0
        --conf spark.sql.extensions=io.delta.sql.DeltaSparkSessionExtension
        --conf spark.sql.catalog.unity=io.unitycatalog.spark.UCSingleCatalog
        --conf spark.sql.catalog.unity.uri=http://unity-catalog:8080
        --conf spark.sql.catalog.unity.token=not-used
    profiles:
      - spark-uc
```

The `spark-uc` profile activates both services. The plain `spark` service (without UC) runs under a different profile and does not include the UC environment variables.

## Startup sequence

1. `unity-catalog` starts; JVM initializes, default catalog and schema are created.
2. Healthcheck passes once the catalog REST endpoint responds.
3. `spark` starts with `depends_on: unity-catalog: condition: service_healthy`.
4. Spark downloads the UC connector jar (via Maven or pre-cached layer) and registers the `unity` catalog.
5. Thrift Server becomes available on port 10000.

## Verifying the UC catalog is visible

```bash
python3 -c "
from pyhive import hive
conn = hive.connect('localhost', port=10000, auth='NOSASL')
cur = conn.cursor()
cur.execute('SHOW CATALOGS')
print(cur.fetchall())
"
# Expected: includes ('unity',)
```

## Network

Both services share the default `docker compose` bridge network. Spark reaches UC at `http://unity-catalog:8080` (service name = DNS hostname).

## Logs

```bash
docker compose logs unity-catalog   # UC server logs separately
docker compose logs spark           # Spark + Thrift Server logs separately
```
