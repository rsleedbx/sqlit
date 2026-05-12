"""Integration tests for Apache Spark (Thrift Server / HiveServer2) database operations.

Notes on Spark SQL quirks:
  * No UPDATE/DELETE on non-Delta tables — those base-class tests are skipped
    via adapter capability flags.
  * No indexes, triggers, or sequences — base tests for those are skipped
    automatically via capability flags.
  * SHOW TABLES returns (namespace, tableName, isTemporary) in Spark 4.x.
  * Uses LIMIT syntax (not TOP / FETCH FIRST).

Requires the ``spark`` docker-compose profile to be running:
    podman-compose --profile spark up -d
"""

from __future__ import annotations

import pytest

from .test_database_base import BaseDatabaseTestsWithLimit, DatabaseTestConfig


class TestSparkIntegration(BaseDatabaseTestsWithLimit):
    """Integration tests for Apache Spark via Thrift Server using pyhive.

    Tests are skipped if Spark is not available (port 10000 closed).
    """

    @property
    def config(self) -> DatabaseTestConfig:
        return DatabaseTestConfig(
            db_type="spark",
            display_name="Apache Spark",
            connection_fixture="spark_connection",
            db_fixture="spark_db",
            create_connection_args=lambda: [],
        )

    def test_primary_key_detection(self, request):
        """Spark SQL tables have no PRIMARY KEY constraint; PK metadata is always empty."""
        pytest.skip("Spark SQL does not support PRIMARY KEY constraints on standard tables.")

    def test_create_spark_connection(self, spark_db, cli_runner):
        """Test creating a Spark connection via CLI."""
        from .fixtures.spark import (
            SPARK_AUTH_MECHANISM,
            SPARK_HOST,
            SPARK_PORT,
        )

        connection_name = "test_create_spark"

        try:
            result = cli_runner(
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
            assert result.returncode == 0
            assert "created successfully" in result.stdout

            result = cli_runner("connection", "list")
            assert connection_name in result.stdout
            assert "Apache Spark" in result.stdout

        finally:
            cli_runner("connection", "delete", connection_name, check=False)
