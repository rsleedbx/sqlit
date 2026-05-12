"""Integration tests for Apache Spark + OSS Unity Catalog.

Requires the spark-uc custom image to be built and the service started:

    cd infra/docker
    podman build -f Dockerfile.spark-uc -t sqlit-spark-uc:latest .
    podman run -d --name sqlit-test-spark-uc --network impalanet --entrypoint bash \\
      -p 10050:10000 -e SPARK_LOG_DIR=/tmp/spark-logs localhost/sqlit-spark-uc:latest \\
      -c "... start-thriftserver.sh ..."

Port 10050 is required: port 10001 is owned by the Qualys Cloud Agent on this Mac
(agentid-service), which intercepts connections and returns HTTP responses that cause
pyhive's Thrift transport to hang waiting for a 1.3 GB payload.

Note: spark.sql.catalog.unity.type=static hides the unity catalog from SHOW CATALOGS;
tests check accessibility via USE unity.default instead.
"""

from __future__ import annotations

import pytest


class TestSparkUnityCatalogIntegration:
    """Integration tests for Spark + Unity Catalog via Thrift Server (pyhive).

    These tests verify the three-level namespace: catalog → schema → table.
    They do not rely on BaseDatabaseTests since the UC image pre-seeds tables
    rather than the fixture creating/dropping them.
    """

    @pytest.fixture(autouse=True)
    def _require_server(self, spark_uc_db):
        self.catalog = spark_uc_db

    def test_show_catalogs(self):
        """USE unity.default succeeds (unity registered as static catalog; not in SHOW CATALOGS)."""
        from tests.fixtures.spark_unity_catalog import (
            SPARK_UC_AUTH_MECHANISM,
            SPARK_UC_HOST,
            SPARK_UC_PORT,
            SPARK_UC_SCHEMA,
        )
        from pyhive import hive

        conn = hive.connect(
            host=SPARK_UC_HOST, port=SPARK_UC_PORT, auth=SPARK_UC_AUTH_MECHANISM
        )
        cursor = conn.cursor()
        # Static catalogs don't show up in SHOW CATALOGS; USE verifies access.
        cursor.execute(f"USE `{self.catalog}`.`{SPARK_UC_SCHEMA}`")
        cursor.execute("SELECT current_catalog()")
        result = cursor.fetchone()
        conn.close()
        assert result is not None

    def test_show_schemas_in_catalog(self):
        """SHOW SCHEMAS IN unity returns at least the default schema."""
        from tests.fixtures.spark_unity_catalog import (
            SPARK_UC_AUTH_MECHANISM,
            SPARK_UC_HOST,
            SPARK_UC_PORT,
        )
        from pyhive import hive

        conn = hive.connect(
            host=SPARK_UC_HOST, port=SPARK_UC_PORT, auth=SPARK_UC_AUTH_MECHANISM
        )
        cursor = conn.cursor()
        cursor.execute(f"SHOW SCHEMAS IN `{self.catalog}`")
        schemas = [row[0] for row in cursor.fetchall()]
        conn.close()
        assert "default" in schemas

    def test_show_tables_in_uc_schema(self):
        """USE unity.default; SHOW TABLES returns UC Delta tables."""
        from tests.fixtures.spark_unity_catalog import (
            SPARK_UC_AUTH_MECHANISM,
            SPARK_UC_HOST,
            SPARK_UC_PORT,
            SPARK_UC_SCHEMA,
        )
        from pyhive import hive

        conn = hive.connect(
            host=SPARK_UC_HOST, port=SPARK_UC_PORT, auth=SPARK_UC_AUTH_MECHANISM
        )
        cursor = conn.cursor()
        cursor.execute(f"USE `{self.catalog}`.`{SPARK_UC_SCHEMA}`")
        cursor.execute("SHOW TABLES")
        tables = [(row[0], row[1]) for row in cursor.fetchall()]
        conn.close()
        assert len(tables) > 0, "Expected at least one table in unity.default"

    def test_adapter_get_databases(self):
        """SparkUnityCatalogAdapter.get_databases() returns at least spark_catalog.

        With spark.sql.catalog.unity.type=static, SHOW CATALOGS returns only eagerly
        registered catalogs (e.g. spark_catalog). The unity catalog is accessible via
        USE but not listed in SHOW CATALOGS.
        """
        from tests.fixtures.spark_unity_catalog import (
            SPARK_UC_AUTH_MECHANISM,
            SPARK_UC_HOST,
            SPARK_UC_PORT,
        )
        from pyhive import hive
        from sqlit.domains.connections.providers.spark_unity_catalog.adapter import (
            SparkUnityCatalogAdapter,
        )

        conn = hive.connect(
            host=SPARK_UC_HOST, port=SPARK_UC_PORT, auth=SPARK_UC_AUTH_MECHANISM
        )
        adapter = SparkUnityCatalogAdapter()
        catalogs = adapter.get_databases(conn)
        conn.close()
        assert len(catalogs) > 0
        assert "spark_catalog" in catalogs

    def test_adapter_get_tables(self):
        """SparkUnityCatalogAdapter.get_tables(database=catalog) returns (schema, table) pairs."""
        from tests.fixtures.spark_unity_catalog import (
            SPARK_UC_AUTH_MECHANISM,
            SPARK_UC_HOST,
            SPARK_UC_PORT,
        )
        from pyhive import hive
        from sqlit.domains.connections.providers.spark_unity_catalog.adapter import (
            SparkUnityCatalogAdapter,
        )

        conn = hive.connect(
            host=SPARK_UC_HOST, port=SPARK_UC_PORT, auth=SPARK_UC_AUTH_MECHANISM
        )
        adapter = SparkUnityCatalogAdapter()
        tables = adapter.get_tables(conn, database=self.catalog)
        conn.close()
        assert len(tables) > 0
        # Each entry is a (schema, table_name) tuple
        for schema, name in tables:
            assert isinstance(schema, str)
            assert isinstance(name, str)

    def test_create_spark_uc_connection(self, cli_runner):
        """Test creating a Spark + Unity Catalog connection via CLI."""
        from tests.fixtures.spark_unity_catalog import (
            SPARK_UC_AUTH_MECHANISM,
            SPARK_UC_HOST,
            SPARK_UC_PORT,
        )

        connection_name = "test_create_spark_uc"
        try:
            result = cli_runner(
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
            assert result.returncode == 0
            assert "created successfully" in result.stdout

            result = cli_runner("connection", "list")
            assert connection_name in result.stdout
            assert "Spark" in result.stdout
        finally:
            cli_runner("connection", "delete", connection_name, check=False)
