"""Apache Spark + OSS Unity Catalog adapter.

Connects via the Spark Thrift Server (HiveServer2 / pyhive) to a Spark instance
that has an OSS Unity Catalog server registered as a named catalog (e.g. "unity").

Three-level namespace: catalog → schema → table.
sqlit model: database = UC catalog, schema = UC schema, table = table.

get_databases()           → SHOW CATALOGS
get_tables(database=cat)  → unity.information_schema.tables (all schemas in catalog)
get_columns(...)          → DESCRIBE {catalog}.{schema}.{table}
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlit.domains.connections.providers.adapters.base import (
    ColumnInfo,
    IndexInfo,
    SequenceInfo,
    TableInfo,
    TriggerInfo,
)
from sqlit.domains.connections.providers.spark.adapter import SparkAdapter

if TYPE_CHECKING:
    from sqlit.domains.connections.domain.config import ConnectionConfig


class SparkUnityCatalogAdapter(SparkAdapter):
    """Adapter for Apache Spark + OSS Unity Catalog via Thrift Server (pyhive).

    Exposes the three-level UC namespace:
      database (sqlit) = catalog (UC), e.g. "unity"
      schema   (sqlit) = schema  (UC), e.g. "default"
      table    (sqlit) = table   (UC)
    """

    @property
    def name(self) -> str:
        return "Spark + Unity Catalog"

    @property
    def install_extra(self) -> str:
        return "spark"

    def get_databases(self, conn: Any) -> list[str]:
        """Return all UC catalogs (SHOW CATALOGS)."""
        cursor = conn.cursor()
        cursor.execute("SHOW CATALOGS")
        return [row[0] for row in cursor.fetchall()]

    def get_tables(self, conn: Any, database: str | None = None) -> list[TableInfo]:
        """Return (schema, table) pairs for all managed/external tables in a catalog.

        OSS Unity Catalog 0.4.x does not expose information_schema, so we enumerate
        schemas via SHOW SCHEMAS IN {catalog} then SHOW TABLES IN {catalog}.{schema}
        for each schema.
        """
        if not database:
            cursor = conn.cursor()
            cursor.execute("SHOW TABLES")
            return [(row[0], row[1]) for row in cursor.fetchall() if not row[2]]

        db_id = self.quote_identifier(database)

        # Get all schemas in the catalog.
        cursor = conn.cursor()
        try:
            cursor.execute(f"SHOW SCHEMAS IN {db_id}")
            schemas = [row[0] for row in cursor.fetchall()]
        except Exception:
            schemas = ["default"]

        # Collect tables from every schema.
        results: list[TableInfo] = []
        for schema in schemas:
            schema_id = self.quote_identifier(schema)
            try:
                c = conn.cursor()
                c.execute(f"SHOW TABLES IN {db_id}.{schema_id}")
                results.extend(
                    (schema, row[1]) for row in c.fetchall() if not row[2]
                )
            except Exception:
                continue
        return results

    def get_views(self, conn: Any, database: str | None = None) -> list[TableInfo]:
        """Return (schema, view) pairs for all views in a catalog.

        OSS Unity Catalog 0.4.x does not expose information_schema; views are not
        distinguishable from tables via SHOW TABLES, so we return an empty list.
        """
        if not database:
            return super().get_views(conn)
        return []

    def get_columns(
        self, conn: Any, table: str, database: str | None = None, schema: str | None = None
    ) -> list[ColumnInfo]:
        """Get columns using DESCRIBE {catalog}.{schema}.{table}."""
        cursor = conn.cursor()
        parts = []
        if database:
            parts.append(self.quote_identifier(database))
        if schema:
            parts.append(self.quote_identifier(schema))
        parts.append(self.quote_identifier(table))
        qualified = ".".join(parts)
        cursor.execute(f"DESCRIBE {qualified}")
        return [
            ColumnInfo(name=row[0], data_type=row[1] or "STRING")
            for row in cursor.fetchall()
            if row[0] and not row[0].startswith("#")
        ]

    def build_select_query(
        self, table: str, limit: int, database: str | None = None, schema: str | None = None
    ) -> str:
        parts = []
        if database:
            parts.append(f"`{database}`")
        if schema:
            parts.append(f"`{schema}`")
        parts.append(f"`{table}`")
        return f"SELECT * FROM {'.'.join(parts)} LIMIT {limit}"

    def get_indexes(self, conn: Any, database: str | None = None) -> list[IndexInfo]:
        return []

    def get_triggers(self, conn: Any, database: str | None = None) -> list[TriggerInfo]:
        return []

    def get_sequences(self, conn: Any, database: str | None = None) -> list[SequenceInfo]:
        return []
