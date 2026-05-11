# Alternative: Single Composite Image

**Status:** Under evaluation — not recommended (build step required)  
**Decision:** [uc-sidecar.md](../uc-sidecar.md)

---

## What it is

A single custom Docker image that bundles both the Spark Thrift Server and the OSS Unity Catalog server. A process supervisor (`supervisord` or a shell entrypoint) starts both processes inside one container.

## Why not recommended

- Requires a `docker build` step before `docker compose up`; adds friction to contributor setup.
- Any Spark or UC version bump requires a rebuild.
- Logs from both processes are interleaved in a single stream, making debugging harder.
- The two-services approach achieves the same result with no build step and independent logs.

## When to reconsider

- If CI environment does not support multi-container networking (e.g., constrained sandbox runners).
- If startup time is a blocker and the JVM-init overhead of two sequential healthchecks becomes unacceptable.

## Sketch (for reference only)

```dockerfile
FROM deltaio/delta-docker:latest

# Install Java 17 for UC server
RUN apt-get install -y openjdk-17-jre-headless

# Download UC server jar
RUN curl -L https://github.com/unitycatalog/unitycatalog/releases/download/v0.2.0/unitycatalog-0.2.0.tar.gz \
    | tar -xz -C /opt/

# Supervisor config starts both Thrift Server and UC server
COPY supervisord.conf /etc/supervisor/conf.d/spark-uc.conf

CMD ["/usr/bin/supervisord"]
```

This requires maintaining `supervisord.conf`, the Dockerfile, and version pins — all of which are eliminated by the two-services approach.
