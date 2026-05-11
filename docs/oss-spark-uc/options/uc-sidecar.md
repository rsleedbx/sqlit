# Option: Unity Catalog Sidecar Strategy

**Decision:** How the OSS Unity Catalog server runs alongside Spark in the test environment.  
**Status:** Decided — Option A (two separate compose services)  
**See also:** [plan.md](../plan.md)

---

## Comparison

| | Option A — Two separate compose services | Option B — Single composite image |
|---|---|---|
| Services | `spark` + `unity-catalog` each from their own image | One custom-built image bundles both |
| Spark image | `deltaio/delta-docker` | Custom `Dockerfile` |
| UC image | `unitycatalog/unitycatalog` | Bundled inside custom image |
| Build step required | ✗ none — `docker compose up` only | ✓ `docker build` before compose |
| Version bumping | Per-image, independent | Rebuild required for any version change |
| Startup ordering | `depends_on` + healthcheck on UC port 8080 | Single container startup |
| Network between Spark and UC | Docker bridge — `http://unity-catalog:8080` | `http://localhost:8080` inside container |
| Debuggability | ✓ each service has its own logs | ✗ logs interleaved in one container |
| Repo artifact | Two image refs in `docker-compose.test.yml` | `infra/docker/Dockerfile.spark-uc` |
| Recommended | **✓ Recommended** | — |

**Recommended: Option A.** Two services are independently versioned, independently debuggable, and require no build step. The UC server startup time is handled by a `healthcheck` on port 8080 before Spark connects.

---

## Alternatives

- [alternatives/uc-sidecar-two-services.md](alternatives/uc-sidecar-two-services.md) — Option A detail
- [alternatives/uc-sidecar-composite.md](alternatives/uc-sidecar-composite.md) — Option B detail
