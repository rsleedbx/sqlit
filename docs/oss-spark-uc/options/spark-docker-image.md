# Option: Spark Docker Image (for testing)

**Decision:** Which Docker image runs the Spark cluster in `docker-compose.test.yml`.  
**Status:** Decided — Option A (`deltaio/delta-docker`)  
**See also:** [plan.md](../plan.md)

---

## Official images with UC pre-installed

No official image from the Delta Lake project or the Unity Catalog project bundles both Spark and the UC connector together.

| Image | Publisher | Spark | Delta | UC connector pre-installed | UC server included |
|---|---|---|---|---|---|
| `unitycatalog/unitycatalog` | Unity Catalog (official) | ✗ | ✗ | ✗ | ✓ (server only) |
| `unitycatalog/unitycatalog-ui` | Unity Catalog (official) | ✗ | ✗ | ✗ | ✗ (UI only) |
| `deltaio/delta-docker` | Delta Lake (official) | ✓ | ✓ | ✗ | ✗ |
| `ilum/spark:3.5.7-unity` | Ilum (community) | ✓ 3.5.7 | ✓ 3.3.2 | ✓ UC 0.2.1 | ✗ |

The UC connector jar (`unitycatalog-spark_2.12`) must always be injected into Spark separately from the UC server — no single image bundles all three (Spark, connector jar, and UC server).

---

## Comparison

| | Option A — `deltaio/delta-docker` | Option B — `bitnami/spark` | Option C — `ilum/spark:3.5.7-unity` |
|---|---|---|---|
| Publisher | Delta Lake (official) | Bitnami / VMware | Ilum (community) |
| Delta Lake pre-installed | ✓ | ✗ must inject jars | ✓ |
| UC connector pre-installed | ✗ downloaded via `--packages` | ✗ | ✓ (0.2.1 — version-lagged) |
| UC connector version control | ✓ one-line change | ✓ one-line change | ✗ fixed to image tag |
| Cold start time (Spark+UC) | ~90–150s (Maven download) | ~90–150s + Delta jars | ~30–60s (no download) |
| Thrift Server default | ✗ must override command | ✗ must override command | ✗ must override command |
| Multi-node compose | ✗ | ✓ | ✗ |
| **Recommended** | **✓** | — | — |

**Recommended: Option A.** Delta Lake is pre-configured and version-matched; the UC connector version is controlled independently of the image. Option C eliminates the Maven cold-start but locks the UC connector to an older version (0.2.1 vs current 0.4.1).

---

## UC connector version compatibility

| UC version | Spark | Scala | Delta | Maven artifact |
|---|---|---|---|---|
| 0.2.0 / 0.2.1 | 3.5.x | 2.12 | 3.2.x | `unitycatalog-spark_2.12:0.2.x` |
| 0.3.0 | 3.5.x | 2.12 | 3.2.x | `unitycatalog-spark_2.12:0.3.0` |
| 0.4.0 | 3.5.x or 4.0 | 2.12 / 2.13 | 3.x or 4.0 | `unitycatalog-spark_2.12:0.4.0` or `unitycatalog-spark_2.13:0.4.0` |
| 0.4.1 | 4.0 or 4.1.x | 2.13 | 4.0 or 4.1 | `unitycatalog-spark_2.13:0.4.1` |

UC 0.4.0 (released February 2026) added Spark 4.0 and Delta 4.0 support using Scala 2.13 artifacts.

---

## Enabling Unity Catalog in the chosen image

The `deltaio/delta-docker` image does not start the Thrift Server by default (its entrypoint is Jupyter Lab) and does not include the UC connector jar. Both are resolved at compose startup:

| Requirement | How it is met |
|---|---|
| Start Thrift Server instead of Jupyter | Override `command` in compose to run `start-thriftserver.sh ... && tail -f logs` |
| UC connector jar | `--packages io.unitycatalog:unitycatalog-spark_2.13:<version>,org.slf4j:slf4j-api:2.0.17` — downloaded from Maven at start; cached in an Ivy volume. Do not add `io.delta:delta-spark` here; Delta jars are already in `$SPARK_HOME/jars/`. |
| UC server running before Spark connects | `depends_on: unity-catalog: condition: service_healthy` with a healthcheck on port 8080 |
| Version parity between UC server and connector | Pin both to the same tag (e.g. `0.3.0`) |

Full compose snippets and verification steps are in [alternatives/spark-docker-deltaio.md](alternatives/spark-docker-deltaio.md).

---

## Alternatives

- [alternatives/spark-docker-deltaio.md](alternatives/spark-docker-deltaio.md) — Option A detail (chosen)
- [alternatives/spark-docker-bitnami.md](alternatives/spark-docker-bitnami.md) — Option B detail
- [alternatives/spark-docker-ilum-unity.md](alternatives/spark-docker-ilum-unity.md) — Option C detail (connector pre-installed, version-lagged)
