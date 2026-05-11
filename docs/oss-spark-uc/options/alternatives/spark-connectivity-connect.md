# Alternative: Spark Connect (gRPC)

**Status:** Under evaluation — not recommended (dep weight)  
**Decision:** [spark-connectivity.md](../spark-connectivity.md)

---

## What it is

Spark Connect is a client-server architecture introduced in Spark 3.4. The client sends an unresolved logical plan (via Protocol Buffers over gRPC) to the Spark server, which resolves and executes it. The Python client is bundled inside `pyspark>=3.4`.

## Requirements

| Requirement | Value |
|---|---|
| Spark server version | 3.4+ (3.5.3+ for OSS UC) |
| Python package | `pyspark>=3.4` |
| Server port | 15002 (gRPC) |
| Server startup flag | `--conf spark.plugins=org.apache.spark.sql.connect.SparkConnectPlugin` |

## How it would work in sqlit

```python
from pyspark.sql import SparkSession

session = SparkSession.builder \
    .remote(f"sc://{host}:{port}") \
    .getOrCreate()

# Execute SQL
df = session.sql("SELECT 1 AS n")
rows = df.collect()
```

The sqlit adapter cannot use `CursorBasedAdapter` (no DB-API cursor); it needs a custom `execute_query` that wraps `session.sql(...).collect()` and maps `Row` objects to sqlit's result format.

## Why not recommended

- `pyspark` is ~400 MB installed; adds significant weight to an otherwise lightweight TUI tool.
- Does not implement DB-API 2.0; requires a custom `QueryExecutor` implementation (more code, no base class reuse).
- The Thrift Server covers the same SQL surface with a 2 MB dep and a standard cursor interface.
- Spark Connect is the better choice if streaming results, Arrow batches, or DataFrame-level interop are needed — none of which sqlit requires.

## When to reconsider

- If `pyhive`/`impyla` drop Spark Thrift support.
- If a future sqlit feature requires Arrow-based large result streaming.
- If OSS UC deprecates Thrift Server access in a future release.
