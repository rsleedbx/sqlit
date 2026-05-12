"""Spark + Unity Catalog fixtures.

The spark-uc service uses a pre-baked custom image (Dockerfile.spark-uc) that
bakes UC + Delta + slf4j jars into SPARK_HOME/jars/ at build time so they are
on the JVM system classloader (required for Thrift Server worker threads).

Port: set SPARK_UC_PORT before starting compose to avoid collisions with system
daemons that bind ports invisibly (root-owned processes don't appear in lsof):

    SPARK_UC_PORT=$(python -c "from tests.fixtures.utils import find_safe_port; print(find_safe_port('localhost', 10050))")
    SPARK_UC_PORT=$SPARK_UC_PORT podman-compose --profile spark-uc up -d

Catalog: spark.sql.catalog.unity.type=static prevents eager UC probing at session
open (avoids ApiException) but also hides the unity catalog from SHOW CATALOGS.
Availability is checked via USE {catalog} instead.
"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from tests.fixtures.utils import cleanup_connection, is_port_open, run_cli

SPARK_UC_HOST = os.environ.get("SPARK_UC_HOST", "localhost")
SPARK_UC_PORT = int(os.environ.get("SPARK_UC_PORT", "10050"))
SPARK_UC_AUTH_MECHANISM = os.environ.get("SPARK_UC_AUTH_MECHANISM", "NONE")
SPARK_UC_CATALOG = os.environ.get("SPARK_UC_CATALOG", "unity")
SPARK_UC_SCHEMA = os.environ.get("SPARK_UC_SCHEMA", "default")


def spark_uc_available() -> bool:
    return is_port_open(SPARK_UC_HOST, SPARK_UC_PORT)


@pytest.fixture(scope="session")
def spark_uc_server_ready() -> bool:
    return spark_uc_available()


@pytest.fixture(scope="function")
def spark_uc_db(spark_uc_server_ready: bool) -> Iterator[str]:
    """Verify Spark-UC is reachable and the unity catalog is accessible.

    Unlike the plain spark fixture, we do not create/drop test tables here
    because the UC catalog already contains pre-seeded Delta tables from the
    unitycatalog/unitycatalog image. The fixture just confirms connectivity
    and yields the catalog name.
    """
    if not spark_uc_server_ready:
        pytest.skip("Spark + Unity Catalog Thrift Server is not available (port unreachable)")

    try:
        from pyhive import hive
    except ImportError:
        pytest.skip("pyhive is not installed")

    try:
        conn = hive.connect(
            host=SPARK_UC_HOST,
            port=SPARK_UC_PORT,
            auth=SPARK_UC_AUTH_MECHANISM,
        )
        cursor = conn.cursor()
        # SHOW CATALOGS does not list statically-registered catalogs (type=static).
        # Verify UC catalog access via USE instead.
        cursor.execute(f"USE {SPARK_UC_CATALOG}.{SPARK_UC_SCHEMA}")
        conn.close()
    except Exception as e:
        pytest.skip(f"cannot connect to Spark + Unity Catalog or access '{SPARK_UC_CATALOG}': {e}")

    yield SPARK_UC_CATALOG


@pytest.fixture(scope="function")
def spark_uc_connection(spark_uc_db: str) -> Iterator[str]:
    """Create a sqlit CLI connection for Spark + Unity Catalog and clean up after test."""
    connection_name = f"test_spark_uc_{os.getpid()}"

    cleanup_connection(connection_name)

    run_cli(
        "connections",
        "add",
        "spark_unity_catalog",
        "--name",
        connection_name,
        "--server",
        SPARK_UC_HOST,
        "--port",
        str(SPARK_UC_PORT),
        "--auth-mechanism",
        SPARK_UC_AUTH_MECHANISM,
    )

    yield connection_name

    cleanup_connection(connection_name)


__all__ = [
    "SPARK_UC_AUTH_MECHANISM",
    "SPARK_UC_CATALOG",
    "SPARK_UC_HOST",
    "SPARK_UC_PORT",
    "SPARK_UC_SCHEMA",
    "spark_uc_available",
    "spark_uc_connection",
    "spark_uc_db",
    "spark_uc_server_ready",
]
