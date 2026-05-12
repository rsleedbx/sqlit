"""Apache Spark adapter via Thrift Server (HiveServer2) using pyhive."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from sqlit.domains.connections.providers.adapters.base import (
    ColumnInfo,
    CursorBasedAdapter,
    IndexInfo,
    SequenceInfo,
    TableInfo,
    TriggerInfo,
)
from sqlit.domains.connections.providers.registry import get_default_port

if TYPE_CHECKING:
    from sqlit.domains.connections.domain.config import ConnectionConfig


class SparkAdapter(CursorBasedAdapter):
    """Adapter for Apache Spark Thrift Server (HiveServer2) using pyhive."""

    @property
    def name(self) -> str:
        return "Apache Spark"

    @property
    def install_extra(self) -> str:
        return "spark"

    @property
    def install_package(self) -> str:
        return "pyhive[hive]"

    @property
    def driver_import_names(self) -> tuple[str, ...]:
        return ("pyhive.hive",)

    @property
    def supports_multiple_databases(self) -> bool:
        return True

    @property
    def supports_cross_database_queries(self) -> bool:
        return True

    @property
    def supports_stored_procedures(self) -> bool:
        return False

    @property
    def supports_indexes(self) -> bool:
        return False

    @property
    def supports_triggers(self) -> bool:
        return False

    @property
    def supports_sequences(self) -> bool:
        return False

    @property
    def default_schema(self) -> str:
        return "default"

    def connect(self, config: ConnectionConfig) -> Any:
        hive = self._import_driver_module(
            "pyhive.hive",
            driver_name=self.name,
            extra_name=self.install_extra,
            package_name=self.install_package,
        )

        endpoint = config.tcp_endpoint
        if endpoint is None:
            raise ValueError("Spark connections require a TCP-style endpoint.")
        port = int(endpoint.port or get_default_port("spark"))

        auth_mechanism = str(config.get_option("auth_mechanism", "NONE"))
        kerberos_service_name = str(config.get_option("kerberos_service_name", "hive"))

        connect_args: dict[str, Any] = {
            "host": endpoint.host,
            "port": port,
            "auth": auth_mechanism,
        }

        if endpoint.database:
            connect_args["database"] = endpoint.database
        if endpoint.username:
            connect_args["username"] = endpoint.username
        if endpoint.password:
            connect_args["password"] = endpoint.password
        if auth_mechanism == "KERBEROS":
            connect_args["kerberos_service_name"] = kerberos_service_name

        connect_args.update(config.extra_options)
        return hive.connect(**connect_args)

    def get_databases(self, conn: Any) -> list[str]:
        cursor = conn.cursor()
        cursor.execute("SHOW DATABASES")
        return [row[0] for row in cursor.fetchall()]

    def get_tables(self, conn: Any, database: str | None = None) -> list[TableInfo]:
        cursor = conn.cursor()
        if database:
            cursor.execute(f"SHOW TABLES IN {self.quote_identifier(database)}")
        else:
            cursor.execute("SHOW TABLES")
        # SHOW TABLES returns: namespace, tableName, isTemporary
        return [(row[0], row[1]) for row in cursor.fetchall() if not row[2]]

    def get_views(self, conn: Any, database: str | None = None) -> list[TableInfo]:
        cursor = conn.cursor()
        try:
            if database:
                cursor.execute(f"SHOW VIEWS IN {self.quote_identifier(database)}")
            else:
                cursor.execute("SHOW VIEWS")
            # SHOW VIEWS returns: namespace, viewName, isTemporary
            return [(row[0], row[1]) for row in cursor.fetchall()]
        except Exception:
            return []

    def get_columns(
        self, conn: Any, table: str, database: str | None = None, schema: str | None = None
    ) -> list[ColumnInfo]:
        cursor = conn.cursor()
        qualified = self.quote_identifier(table)
        if database:
            qualified = f"{self.quote_identifier(database)}.{qualified}"
        cursor.execute(f"DESCRIBE {qualified}")
        # DESCRIBE returns: col_name, data_type, comment
        # Rows with empty col_name are partition/metadata separators — skip them.
        return [
            ColumnInfo(name=row[0], data_type=row[1] or "STRING")
            for row in cursor.fetchall()
            if row[0] and not row[0].startswith("#")
        ]

    def get_procedures(self, conn: Any, database: str | None = None) -> list[str]:
        return []

    def get_indexes(self, conn: Any, database: str | None = None) -> list[IndexInfo]:
        return []

    def get_triggers(self, conn: Any, database: str | None = None) -> list[TriggerInfo]:
        return []

    def get_sequences(self, conn: Any, database: str | None = None) -> list[SequenceInfo]:
        return []

    def quote_identifier(self, name: str) -> str:
        escaped = name.replace("`", "``")
        return f"`{escaped}`"

    def build_select_query(
        self, table: str, limit: int, database: str | None = None, schema: str | None = None
    ) -> str:
        if database:
            return f"SELECT * FROM `{database}`.`{table}` LIMIT {limit}"
        return f"SELECT * FROM `{table}` LIMIT {limit}"
