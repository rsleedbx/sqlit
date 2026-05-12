# Tracker — OSS Spark + OSS Unity Catalog

**Back to plan:** [plan.md](plan.md) · **Chronology:** [chronology.md](chronology.md)

---

## Design decisions

| # | Decision | Options doc | Status |
|---|---|---|---|
| 1 | Spark connectivity (protocol + driver) | [options/spark-connectivity.md](options/spark-connectivity.md) | **✓ Option A — Thrift Server, `pyhive[hive]`** |
| 2 | Docker Spark image | [options/spark-docker-image.md](options/spark-docker-image.md) | **✓ Option A — `deltaio/delta-docker`** |
| 3 | UC sidecar strategy | [options/uc-sidecar.md](options/uc-sidecar.md) | **✓ Option A — two separate compose services** |

## Phase 0 — Validate blockers

`docker` and `podman` are interchangeable for running containers. Use `podman-compose` (the Python tool, `brew install podman-compose`) for any command that uses `--profile`; the built-in `podman compose` subcommand misdetects `docker-compose` as v1 on macOS and silently drops the `--profile` flag. For non-profile commands either tool works. Pytest integration tests use `is_port_open()` (TCP socket) — fully container-runtime-agnostic; no Docker/Podman interaction at all. The sqlit Docker auto-discovery feature uses the **Docker Python SDK** (`docker>=7.0.0`, `docker.from_env()`) — no `docker` CLI binary required. It reads `DOCKER_HOST` and speaks the Docker REST API over a Unix socket; Podman's Docker-compatible socket works directly: `export DOCKER_HOST=unix://$XDG_RUNTIME_DIR/podman/podman.sock`. On Podman Desktop (macOS), the socket is often already registered at `/var/run/docker.sock`.

| Step | Action | Status | Result |
|---|---|---|---|
| 0a | `docker/podman pull deltaio/delta-docker` — start with Thrift entrypoint override, confirm port 10000 opens | ✓ done | Port 10000 open; `ThriftBinaryCLIService started` confirmed in logs |
| 0b | `pyhive[hive]` `SELECT 1` against port 10000 — confirm DB-API cursor works | ✓ done | `(1,)` returned; `SHOW DATABASES` returns `[('default',)]` |
| 0c | `docker/podman pull unitycatalog/unitycatalog` — confirm catalog API on port 8080 responds | ✓ done | `GET /api/2.1/unity-catalog/catalogs` returns `{"catalogs":[{"name":"unity",...}]}` |
| 0d | `docker/podman compose up --profile spark-uc` — `SHOW CATALOGS` returns `unity` | ✓ done | `USE unity.default; SHOW TABLES` returns 4 UC tables; beeline confirmed from inside container |

### 0a/0b learnings

| Finding | Detail |
|---|---|
| Image entrypoint | `bash startup.sh` — must override with `--entrypoint bash` to run Thrift Server |
| Delta version | Image ships with Delta 4.0.1, Scala **2.13** (not 2.12). Delta jars are pre-installed; do not add to `--packages` in the spark-uc profile. |
| Spark version | 4.1.1 (not 3.5.x) |
| Ivy cache path | `/home/NBuser/.ivy2.5.2/` (not `.ivy2`) |
| Maven proxy | Podman VMs have no direct Maven Central access; Databricks Maven proxy works via `--repositories https://maven-proxy.dev.databricks.com` |
| Ivy settings.xml | Spark's `MavenUtils` ignores `ivy.settings.file` system property; use `--repositories` flag instead |
| Auth | `auth='NOSASL'` fails; server uses SASL/ANONYMOUS — use `auth='NONE'` in pyhive |
| `ivysettings.xml` | Created at `infra/docker/ivysettings.xml`; mount into container at `/home/NBuser/ivysettings.xml` (unused after finding `--repositories` works) |
| UC connector version | Spark 4.1.1 requires UC 0.4.1+; UC 0.4.0 was built for Spark 4.0.0. Add `org.slf4j:slf4j-api:2.0.17` to `--packages` alongside the UC jar to resolve slf4j conflict. |
| `spark.sql.catalog.*.type=static` | Required for Spark 4.x; prevents `ApiException: Catalog not found: spark_catalog` from Thrift Server metadata introspection. |

### 0d learnings

| Finding | Detail |
|---|---|
| Thrift Server classloader | `--packages` jars go into the SparkContext executor classloader, NOT the driver system classloader used by Thrift worker threads. `SHOW CATALOGS` / session open triggers catalog plugin class loading on those threads → `ClassNotFoundException`. |
| SPARK_CLASSPATH deprecated | `SPARK_CLASSPATH` env var is deprecated in Spark 4.x and is no longer read by `bin/spark-class`. Setting it has no effect. |
| Fix: copy jars to `SPARK_HOME/jars/` | Jars in `/opt/spark/jars/` are in the JVM `-cp` at process start, visible to all threads. Requires `--user root` since the directory is owned by `spark`. |
| No `spark_catalog` remap | Do NOT remap `spark_catalog` to `UCSingleCatalog`. `spark_catalog` is eagerly loaded at each Thrift session open → `ClassNotFoundException` even with jars on classpath (class not yet in Spark's V2 plugin registry). Leave as `DeltaCatalog`. |
| `unity` catalog lazy loading | `spark.sql.catalog.unity=UCSingleCatalog` is loaded lazily on first access (`USE unity` / query). By then jars are in `SPARK_HOME/jars/` and the class resolves. |
| `spark.sql.catalog.unity.type=static` | Still required; prevents Spark 4.x from probing UC server for `spark_catalog` during Thrift metadata introspection. |
| pyhive via host port | pyhive `auth='NONE'` hangs when connecting to `spark-uc` on port 10001 from Mac host. Root cause identified in Phase 3: the Qualys Cloud Agent (`agentid-service`) owns port 10001 on all Mac interfaces; connections never reach the container. Use port 10050 instead. This was NOT a Podman networking quirk and NOT related to the container running as root. |
| Working compose command | `start-thriftserver.sh` with `spark_catalog=DeltaCatalog` + `unity=UCSingleCatalog + type=static`; jars pre-copied to `SPARK_HOME/jars/` as root in startup script. |

## Phase 1 — OSS Spark provider

| Step | Action | Status |
|---|---|---|
| 1a | Add `DatabaseType.SPARK` to enum + `DATABASE_TYPE_DISPLAY_ORDER` | ✓ done |
| 1b | Add `sqlit/domains/connections/providers/spark/` (schema, adapter, provider) | ✓ done |
| 1c | Add `spark = ["pyhive[hive]>=0.7.0"]` optional extra in `pyproject.toml` | ✓ done |
| 1d | Add `spark` service to `infra/docker/docker-compose.test.yml` | ✓ done (service already existed) |
| 1e | Add `tests/test_spark.py` + `tests/fixtures/spark.py` integration tests | ✓ done |

**End state:** `sqlit connections add spark --server localhost --port 10000` + `SELECT 1` returns a result.

## Phase 2 — OSS Spark + Unity Catalog provider

| Step | Action | Status |
|---|---|---|
| 2a | Add `DatabaseType.SPARK_UNITY_CATALOG` to enum + display order | ✓ done |
| 2b | Add `sqlit/domains/connections/providers/spark_unity_catalog/` | ✓ done |
| 2c | `unity-catalog` sidecar + `spark-uc` compose profile | ✓ done (from Phase 0d) |
| 2d | Add `tests/test_spark_unity_catalog.py` + `tests/fixtures/spark_unity_catalog.py` | ✓ done |

**End state:** `SHOW CATALOGS` returns the UC catalog; `SELECT` from a UC Delta table returns rows from inside the container. Host-side pyhive hung on port 10001 (Qualys); fixed in Phase 3.

## Phase 3 — Custom Docker image (pre-baked jars, NBuser runtime) + port fix

> **Note on what was actually required:** The minimum fix to unblock pyhive from the host was
> a single change: map `spark-uc` to host port 10050 instead of 10001 (step 3c).
> Steps 3a and 3b (custom Dockerfile, switching to NBuser at runtime) were built under the
> false hypothesis that "root container user causes SASL hang through Podman". They were not
> needed for correctness. They are still valuable (faster startup, no runtime Maven download)
> but were motivated by the wrong root cause.

| Step | Action | Status |
|---|---|---|
| 3a | Write `infra/docker/Dockerfile.spark-uc` — pre-bake UC + Delta + slf4j jars at build time (as root), switch to NBuser at runtime | ✓ done (motivated by wrong theory; retains startup-speed benefit) |
| 3b | Update `spark-uc` compose service to use `build: Dockerfile.spark-uc`, remove `user: root`, remove ivy-cache volume | ✓ done (same caveat) |
| 3c | **The actual fix.** Change host port 10001 → 10050; Qualys owns 10001 on all Mac interfaces | ✓ done |
| 3d | Fix adapter: OSS UC 0.4.x has no `information_schema`; use `SHOW SCHEMAS` + `SHOW TABLES` per schema | ✓ done |
| 3e | Fix tests: `SHOW CATALOGS` omits statically-registered catalogs (`type=static`); check UC access via `USE` instead | ✓ done |
| 3f | All 6 `test_spark_unity_catalog.py` tests pass from Mac host | ✓ done |

**End state:** `pyhive` connects from the Mac host on port 10050; `USE unity.default; SHOW TABLES` returns UC Delta tables; all integration tests pass.

### Phase 3 learnings

| Finding | Detail |
|---|---|
| Delta jars NOT pre-installed in SPARK_HOME/jars | `deltaio/delta-docker` ships Delta jars in Ivy cache (`~/.ivy2.5.2/`) for `--packages` use, not in `/opt/spark/jars/`. Both Delta and UC jars must be explicitly copied into `/opt/spark/jars/` for the Thrift Server system classloader. |
| Root cause of pyhive hang: Qualys owns port 10001 | `agentid-service` (Qualys Cloud Agent, PID visible in `netstat -anv` but not in unprivileged `lsof`) binds TCP 10001 on all Mac interfaces — `127.0.0.1`, and both VPN/physical IPs. limactl (Podman's Lima VM host-side forwarder) cannot bind port 10001 because Qualys has all sockets first. Connections to `localhost:10001` therefore go to Qualys, not into the VM. |
| Why pyhive hangs (not just fails) | Qualys's HTTP server accepts the TCP connection and sends back `HTTP/1.1 400 Bad Request\r\nServer: Qualys-Correlation\r\n...`. pyhive uses the Thrift binary transport, which reads the first 5 bytes of any response as `status(1) + length(4 big-endian)`. The bytes `HTTP/` decode to length = 0x5454502F = 1,414,676,527 bytes ≈ 1.3 GB. pyhive then blocks waiting for 1.3 GB of data that never arrives. TCP stays open; the call never returns. |
| Why Qualys wasn't detected earlier | `lsof -nP -iTCP:10001 -sTCP:LISTEN` returns nothing without `sudo` — `agentid-service` runs as root. `netstat -anv` does show the process name (`agentid-service:4861`) but we ran `netstat -an` (no `-v`) early on and missed it. The diagnostic that found it: `curl http://localhost:10001/` → `Server: Qualys-Correlation`. **Future port conflict check: `netstat -anv | grep "\.PORT "` (with `-v` for process name) or `curl http://localhost:PORT/`**. |
| Port 10050 is owned by limactl | `netstat -anv` shows `limactl:36785` owns `127.0.0.1:10050`. limactl IS Podman's host-side port forwarder (Lima VM manager). Connections to localhost:10050 correctly route Mac → limactl → Lima VM → container. |
| Wild goose chase summary | Tried in order: (1) container running as root (no — NBuser containers on other ports also hung), (2) Podman default vs custom bridge network (no — impalanet containers on port 10001 still hung), (3) port 10001 itself. Port was the answer, Qualys was the cause. |
| `SHOW CATALOGS` omits static catalogs | `spark.sql.catalog.unity.type=static` prevents the Thrift Server from eagerly probing the UC server (avoids `ApiException`), but the `unity` catalog is then invisible to `SHOW CATALOGS`. UC tables are still accessible via `USE unity.default; SHOW TABLES`. |
| OSS UC 0.4.x has no `information_schema` | `information_schema.tables` does not exist in OSS Unity Catalog 0.4.x. Use `SHOW SCHEMAS IN {catalog}` + `SHOW TABLES IN {catalog}.{schema}` to enumerate all tables. |

## Active processes

_None._

## Resume commands

```bash
cd /Users/robert.lee/github/sqlit
git checkout osspsarkuc
```
