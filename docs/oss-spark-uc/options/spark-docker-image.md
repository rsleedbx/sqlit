# Option: Spark Docker Image (for testing)

**Decision:** Which Docker image runs the Spark cluster in `docker-compose.test.yml`.  
**Status:** Decided — Option A (`deltaio/delta-docker`)  
**See also:** [plan.md](../plan.md)

---

## Comparison

| | Option A — `deltaio/delta-docker` | Option B — `bitnami/spark` |
|---|---|---|
| Publisher | Delta Lake (official) | Bitnami / VMware |
| Delta Lake pre-installed | ✓ yes | ✗ must inject jars manually |
| Thrift Server enabled by default | ✓ yes | ✓ yes (via `SPARK_MODE=master`) |
| Python / PySpark included | ✓ yes | ✓ yes |
| UC connector jars injectable | ✓ via environment / entrypoint args | ✓ via `spark-defaults.conf` volume mount |
| Image purpose | Development + Delta SQL testing | General-purpose Spark cluster |
| Multi-node compose support | ✗ single-node only | ✓ master + worker topology |
| Image size (approx.) | ~2 GB | ~1.5 GB |
| Recommended | **✓ Recommended** | — |

**Recommended: Option A.** Delta Lake is pre-configured and the image is maintained by the Delta Lake project, so version parity between Spark and Delta jars is guaranteed. The sqlit tests are single-node SQL tests, so the lack of multi-node topology is not a constraint.

---

## Alternatives

- [alternatives/spark-docker-deltaio.md](alternatives/spark-docker-deltaio.md) — Option A detail
- [alternatives/spark-docker-bitnami.md](alternatives/spark-docker-bitnami.md) — Option B detail
