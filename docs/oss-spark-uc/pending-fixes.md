# Pending fixes — OSS Spark + UC docs

**Source:** research session 2026-05-11  
**Apply to:** files listed below  
**Do not apply speculatively** — each change is exact; apply only what is listed.

---

## Summary of findings

The `deltaio/delta-docker:latest` image (as of 2026-05) ships with Spark **4.1.1** and Delta **4.0.1**.  
The compose snippet and version tables in the docs were written for Spark 4.0.0 + UC 0.4.0.  
Three issues block phase 0d (`SHOW CATALOGS` returns `unity`):

| # | Issue | Fix |
|---|---|---|
| 1 | UC connector `0.4.0` was built for Spark 4.0.0; UC `0.4.1` (Apr 2026) adds Spark 4.1.x support | Bump `unitycatalog-spark_2.13` to `0.4.1` everywhere |
| 2 | `delta-spark_2.13:4.0.1` in `--packages` conflicts with the Delta 4.0.1 jars already in `$SPARK_HOME/jars/` | Remove `delta-spark` from `--packages` entirely in the spark-uc compose block |
| 3 | `org.slf4j:slf4j-api:2.0.17` must be in `--packages` to resolve an slf4j version conflict at Thrift Server startup | Add it to `--packages` in the spark-uc compose block |
| 4 | `spark.sql.catalog.unity.type=static` is required for Spark 4.x to prevent `ApiException: Catalog not found: spark_catalog` during Thrift Server metadata introspection | Add the conf to the spark-uc compose block |

**References:**

| Source | URL | What it confirms |
|---|---|---|
| Jacek Laskowski demo | https://books.japila.pl/unity-catalog-internals/demo/spark-connector/ | Spark 4.1.1 + Delta 4.1.0 + UC 0.4.1 + slf4j 2.0.17 working end-to-end |
| Delta Lake 4.1.0 release blog | https://delta.io/blog/2026-03-01-delta-lake-4-1-0-released/ | Spark 4.1.0 + Delta 4.1.0 + UC 0.4.0 working; new artifact ID `delta-spark_4.1_2.13`; corroborates leaving `spark_catalog` as DeltaCatalog |
| UC GitHub issue #1366 | https://github.com/unitycatalog/unitycatalog/issues/1366 | slf4j dependency conflict is a confirmed open upstream bug (Feb 2026); shaded-jar fix PR #1367 not yet merged |

**Alternative `spark_catalog` strategy (from Delta 4.1.0 blog):** Instead of remapping `spark_catalog` to `UCSingleCatalog` + `type=static`, leave it as `DeltaCatalog` and set `spark.sql.defaultCatalog=unity`. This avoids the `NOT_FOUND: spark_catalog` error without the `type=static` flag. The `type=static` approach (Jacek demo) and the default-catalog approach (Delta blog) both work; the compose in this repo uses `type=static`.

---

## File 1 — `docs/oss-spark-uc/options/alternatives/spark-docker-deltaio.md`

### Change 1a — Image details table

Find and update the Delta version row:

| Field | Old | New |
|---|---|---|
| Delta version | `**4.0.1**, Scala **2.13**` | `**4.0.1**, Scala **2.13**` — no change (image bundles 4.0.1; see UC connector note below) |

No change to this row.

### Change 1b — UC connector version table (bottom of file)

Find the table row:

```
|| UC Spark connector | `--packages io.unitycatalog:unitycatalog-spark_2.13:<version>` | Scala 2.13, UC 0.4.0+ |
```

Replace with:

```
|| UC Spark connector | `--packages io.unitycatalog:unitycatalog-spark_2.13:<version>` | Scala 2.13, UC 0.4.1+ |
```

### Change 1c — Compose: OSS Spark only (Delta, no UC)

Find the `--packages` line in the OSS-Spark-only compose block:

```
        --packages "io.delta:delta-spark_2.13:4.0.1"
```

Keep this block unchanged. The Delta-only (no UC) compose block does not have the conflict issues — Delta is referenced here to ensure the correct version is used if the image ever updates. No change.

### Change 1d — Compose: OSS Spark + OSS Unity Catalog

Find the `--packages` line in the spark-uc compose block:

```
          --packages "io.delta:delta-spark_2.13:4.0.1,io.unitycatalog:unitycatalog-spark_2.13:0.4.0"
```

Replace with:

```
          --packages "io.unitycatalog:unitycatalog-spark_2.13:0.4.1,org.slf4j:slf4j-api:2.0.17"
```

Find the line immediately after `--conf "spark.sql.catalog.unity.token=not-used"` in the same block:

```
          --conf "spark.sql.catalog.unity.token=not-used"
```

Replace with (adding `type=static` on a new line):

```
          --conf "spark.sql.catalog.unity.token=not-used"
          --conf "spark.sql.catalog.unity.type=static"
```

### Change 1e — UC connector version pinning note

Find the sentence:

```
UC 0.3.0 and earlier used Scala 2.12 artifacts. UC 0.4.0+ supports Scala 2.13. Since the image uses Scala 2.13, UC 0.4.0+ is required.
```

Replace with:

```
UC 0.3.0 and earlier used Scala 2.12 artifacts. UC 0.4.0+ supports Scala 2.13. Since the image ships with Spark 4.1.1 and Scala 2.13, UC 0.4.1+ is required.
```

### Change 1f — Known behavior section

Append new bullets to the "Known behavior" list at the bottom of the file:

```
- `spark.sql.catalog.unity.type=static` prevents Spark 4.x from raising `ApiException: Catalog not found: spark_catalog` when the Thrift Server's metadata introspection touches the default catalog.
- Delta jars are pre-installed in `$SPARK_HOME/jars/` in the image. Do not add `io.delta:delta-spark_2.13` to `--packages` in the spark-uc profile — it creates a duplicate-jar conflict. The Delta-only profile still includes it explicitly as a version pin.
- The `org.slf4j:slf4j-api:2.0.17` entry in `--packages` resolves a known dependency conflict between the UC connector and Spark's bundled slf4j (tracked upstream at https://github.com/unitycatalog/unitycatalog/issues/1366; shaded-jar fix not yet released).
- **Alternative to `type=static`:** Leave `spark.sql.catalog.spark_catalog` mapped to `org.apache.spark.sql.delta.catalog.DeltaCatalog` (default) and set `spark.sql.defaultCatalog=unity`. This also avoids the `NOT_FOUND: spark_catalog` error and is the approach used in the Delta 4.1.0 release blog. The current compose uses `type=static` instead.
```

---

## File 2 — `docs/oss-spark-uc/options/spark-docker-image.md`

### Change 2a — UC connector version compatibility table

Find the table row for UC 0.4.0:

```
|| 0.4.0 | 3.5.x or 4.0 | 2.12 / 2.13 | 3.x or 4.0 | `unitycatalog-spark_2.12:0.4.0` or `unitycatalog-spark_2.13:0.4.0` |
```

Replace with (add a new row below it):

```
|| 0.4.0 | 3.5.x or 4.0 | 2.12 / 2.13 | 3.x or 4.0 | `unitycatalog-spark_2.12:0.4.0` or `unitycatalog-spark_2.13:0.4.0` |
|| 0.4.1 | 4.0 or 4.1.x | 2.13 | 4.0 or 4.1 | `unitycatalog-spark_2.13:0.4.1` |
```

### Change 2d — Delta artifact naming note

After the UC connector version compatibility table, append a new note paragraph:

```
Delta 4.1.0 introduced a new artifact naming convention that includes the Spark major version: `io.delta:delta-spark_4.1_2.13:4.1.0`. The old name `io.delta:delta-spark_2.13:4.1.0` is still published as a backward-compatible alias. Either works; prefer the new name for Delta 4.1.0+ when the image is updated to ship Delta 4.1.x.
```

### Change 2b — Enabling Unity Catalog table

Find the UC connector jar row:

```
|| UC connector jar | `--packages io.unitycatalog:unitycatalog-spark_2.12:<version>` — downloaded from Maven at start; cached in an Ivy volume |
```

Replace with:

```
|| UC connector jar | `--packages io.unitycatalog:unitycatalog-spark_2.13:<version>,org.slf4j:slf4j-api:2.0.17` — downloaded from Maven at start; cached in an Ivy volume. Do not add `io.delta:delta-spark` here; Delta jars are already in `$SPARK_HOME/jars/`. |
```

### Change 2c — Recommended option blurb

Find:

```
Option C eliminates the Maven cold-start but locks the UC connector to an older version (0.2.1 vs current 0.3.0/0.4.0).
```

Replace with:

```
Option C eliminates the Maven cold-start but locks the UC connector to an older version (0.2.1 vs current 0.4.1).
```

---

## File 3 — `docs/oss-spark-uc/options/spark-connectivity.md`

### Background

The connectivity decision doc justifies choosing Thrift Server partly because "pyhive is a
single driver across all three targets (OSS Spark, OSS Spark + UC, Databricks managed
Spark)." Research found this claim is unverified for Databricks and likely incorrect.

| Finding | Source |
|---|---|
| `databricks-dbapi` (pyhive wrapper for Databricks) archived and deprecated since 2022 | github.com/crflynn/databricks-dbapi — maintainer redirects to `databricks-sql-connector` |
| No modern (2024+) working example of pyhive connecting to Databricks SQL warehouse found | Multiple searches; all pyhive+Databricks examples are 2019–2022 |
| pyhive has known unfixed error-handling bugs with Databricks | PyHive issue #407 — bad `http_path` / auth failures raise `EOFError` instead of useful errors |
| Databricks officially maintains `databricks-sql-connector` (v4.2.6, April 2026) | Databricks docs; connector is DB-API 2.0 compatible |

**Verdict:** The Thrift Server choice for OSS Spark is sound. The "covers Databricks too with the same driver" justification is not supported by current evidence. Databricks requires `databricks-sql-connector`.

**Impact on architecture:** Two drivers instead of one, but both are DB-API 2.0 — `CursorBasedAdapter` still works for both. The Databricks provider will need `databricks-sql-connector` in its optional extra, not `pyhive[hive]`.

### Change 3a — Driver sub-decision table

Find the row:

```
|| Already in project | ✗ | ✓ | ✗ |
```

(This is in the `pyhive[hive]` / `impyla` / `databricks-sql-connector` comparison table.)

Find the row for "Single driver across all three targets":

```
|| Single driver across all three targets | **✓** | ✓ | ✗ |
```

Replace with:

```
|| Single driver across OSS targets | **✓** | ✓ | ✗ |
|| Databricks SQL warehouse (current) | ✗ deprecated | ✗ deprecated | ✓ |
```

### Change 3b — Recommendation blurb

Find:

```
**Recommended: `pyhive[hive]`** — one driver covers OSS Spark (TCP), OSS UC (TCP), and Databricks (HTTPS + HTTP transport). Only the schema fields differ per target: OSS uses `port=10000` + `auth=NOSASL`; Databricks uses `port=443` + `transportMode=http` + `http_path` + `auth=CUSTOM` + token. A single `SparkAdapter` handles all three by reading those fields from the connection config.
```

Replace with:

```
**Recommended: `pyhive[hive]` for OSS targets.** Covers OSS Spark (TCP/10000) and OSS Spark + UC (TCP/10000). For Databricks managed Spark, `pyhive` is deprecated — Databricks requires `databricks-sql-connector` (DB-API 2.0; actively maintained through April 2026). Both drivers share `CursorBasedAdapter`; the Databricks provider uses `databricks-sql-connector` as its optional extra instead of `pyhive[hive]`.
```

### Change 3c — Recommended column in main table

Find the Recommended row in the Option A / Option B comparison table:

```
|**Recommended** | **✓ Recommended** | — |
```

No change — Thrift Server is still correct for OSS. The Databricks driver change is a provider-level concern, not a protocol-level concern.

---

## File 4 — `docs/oss-spark-uc/plan.md`

### Change 3a — Key facts table

Find the UC minimum Spark version row:

```
|| OSS UC minimum Spark version | 3.5.3 |
```

Replace with:

```
|| OSS UC minimum Spark version | 3.5.3 (UC 0.2–0.3); 4.1.x requires UC 0.4.1+ |
```

Find the UC Spark connector package row:

```
|| UC Spark connector package | `io.unitycatalog:unitycatalog-spark_2.12:<version>` |
```

Replace with:

```
|| UC Spark connector package | `io.unitycatalog:unitycatalog-spark_2.13:<version>` (Scala 2.13 required for Spark 4.x) |
```

---

## File 5 — `docs/oss-spark-uc/tracker.md`

### Change 5a — 0a/0b learnings table

Find the Delta version row:

```
|| Delta version | Image ships with Delta 4.0.1, Scala **2.13** (not 2.12); use `delta-spark_2.13:4.0.1` |
```

Replace with:

```
|| Delta version | Image ships with Delta 4.0.1, Scala **2.13** (not 2.12). Delta jars are pre-installed; do not add to `--packages` in the spark-uc profile. |
```

Find the Spark version row:

```
|| Spark version | 4.1.1 (not 3.5.x) |
```

No change.

Append new rows to the learnings table (after the Ivy settings.xml row):

```
|| UC connector version | Spark 4.1.1 requires UC 0.4.1+; UC 0.4.0 was built for Spark 4.0.0. Add `org.slf4j:slf4j-api:2.0.17` to `--packages` alongside the UC jar to resolve slf4j conflict (tracked: https://github.com/unitycatalog/unitycatalog/issues/1366). |
|| `spark.sql.catalog.*.type=static` | Required for Spark 4.x; prevents `ApiException: Catalog not found: spark_catalog` from Thrift Server metadata introspection. |
|| Delta artifact naming | Delta 4.1.0 introduced `delta-spark_4.1_2.13` as the preferred artifact ID. The old `delta-spark_2.13` alias still works. Relevant when the image is updated past Delta 4.0.1. |
```
