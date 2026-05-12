"""Spark Thrift Server fixtures."""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest

from tests.fixtures.utils import cleanup_connection, is_port_open, run_cli

SPARK_HOST = os.environ.get("SPARK_HOST", "localhost")
SPARK_PORT = int(os.environ.get("SPARK_PORT", "10000"))
SPARK_DATABASE = os.environ.get("SPARK_DATABASE", "test_sqlit")
SPARK_AUTH_MECHANISM = os.environ.get("SPARK_AUTH_MECHANISM", "NONE")


def spark_available() -> bool:
    return is_port_open(SPARK_HOST, SPARK_PORT)


@pytest.fixture(scope="session")
def spark_server_ready() -> bool:
    return spark_available()


@pytest.fixture(scope="function")
def spark_db(spark_server_ready: bool) -> Iterator[str]:
    """Set up Spark test database and tables.

    Spark SQL quirks:
      * No UPDATE/DELETE on non-Delta tables — base tests for those are skipped
        via adapter capability flags.
      * No traditional indexes, triggers, or sequences.
      * SHOW TABLES returns (namespace, tableName, isTemporary).
    """
    if not spark_server_ready:
        pytest.skip("Spark Thrift Server is not available")

    try:
        from pyhive import hive
    except ImportError:
        pytest.skip("pyhive is not installed")

    try:
        conn = hive.connect(
            host=SPARK_HOST,
            port=SPARK_PORT,
            auth=SPARK_AUTH_MECHANISM,
        )
    except Exception as e:
        pytest.skip(f"cannot connect to Spark: {e}")

    cursor = conn.cursor()
    try:
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {SPARK_DATABASE}")
        cursor.execute(f"USE {SPARK_DATABASE}")

        for stmt in [
            "DROP VIEW IF EXISTS test_user_emails",
            "DROP TABLE IF EXISTS test_users",
            "DROP TABLE IF EXISTS test_products",
        ]:
            try:
                cursor.execute(stmt)
            except Exception:
                pass

        cursor.execute("""
            CREATE TABLE test_users (
                id INT,
                name STRING,
                email STRING
            )
        """)

        cursor.execute("""
            CREATE TABLE test_products (
                id INT,
                name STRING,
                price DECIMAL(10,2),
                stock INT
            )
        """)

        cursor.execute("""
            INSERT INTO test_users VALUES
            (1, 'Alice', 'alice@example.com'),
            (2, 'Bob', 'bob@example.com'),
            (3, 'Charlie', 'charlie@example.com')
        """)

        cursor.execute("""
            INSERT INTO test_products VALUES
            (1, 'Widget', 9.99, 100),
            (2, 'Gadget', 19.99, 50),
            (3, 'Gizmo', 29.99, 25)
        """)

        cursor.execute("""
            CREATE VIEW test_user_emails AS
            SELECT id, name, email FROM test_users WHERE email IS NOT NULL
        """)
    except Exception as e:
        try:
            conn.close()
        except Exception:
            pass
        pytest.skip(f"Failed to setup Spark database: {e}")
    finally:
        try:
            cursor.close()
        except Exception:
            pass

    try:
        conn.close()
    except Exception:
        pass

    yield SPARK_DATABASE

    try:
        conn = hive.connect(
            host=SPARK_HOST,
            port=SPARK_PORT,
            auth=SPARK_AUTH_MECHANISM,
        )
        cursor = conn.cursor()
        try:
            cursor.execute(f"USE {SPARK_DATABASE}")
            for stmt in [
                "DROP VIEW IF EXISTS test_user_emails",
                "DROP TABLE IF EXISTS test_users",
                "DROP TABLE IF EXISTS test_products",
            ]:
                try:
                    cursor.execute(stmt)
                except Exception:
                    pass
        finally:
            cursor.close()
            conn.close()
    except Exception:
        pass


@pytest.fixture(scope="function")
def spark_connection(spark_db: str) -> Iterator[str]:
    """Create a sqlit CLI connection for Spark and clean up after test."""
    connection_name = f"test_spark_{os.getpid()}"

    cleanup_connection(connection_name)

    run_cli(
        "connections",
        "add",
        "spark",
        "--name",
        connection_name,
        "--server",
        SPARK_HOST,
        "--port",
        str(SPARK_PORT),
        "--database",
        spark_db,
        "--auth-mechanism",
        SPARK_AUTH_MECHANISM,
    )

    yield connection_name

    cleanup_connection(connection_name)


__all__ = [
    "SPARK_AUTH_MECHANISM",
    "SPARK_DATABASE",
    "SPARK_HOST",
    "SPARK_PORT",
    "spark_available",
    "spark_connection",
    "spark_db",
    "spark_server_ready",
]
