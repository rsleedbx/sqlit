"""Connection schema for Apache Spark + OSS Unity Catalog (Thrift Server / HiveServer2)."""

from sqlit.domains.connections.providers.schema_helpers import (
    SSH_FIELDS,
    ConnectionSchema,
    FieldType,
    SchemaField,
    SelectOption,
    _password_field,
    _port_field,
    _server_field,
    _username_field,
)

SCHEMA = ConnectionSchema(
    db_type="spark_unity_catalog",
    display_name="Spark + Unity Catalog",
    fields=(
        _server_field(),
        _port_field("10000"),
        SchemaField(
            name="database",
            label="Default Catalog",
            placeholder="unity",
            required=False,
            description="UC catalog to use by default. Leave blank to browse all catalogs.",
        ),
        _username_field(required=False),
        _password_field(),
        SchemaField(
            name="auth_mechanism",
            label="Auth Mechanism",
            field_type=FieldType.SELECT,
            options=(
                SelectOption("NONE", "None (SASL Anonymous)"),
                SelectOption("PLAIN", "PLAIN (username/password)"),
                SelectOption("KERBEROS", "Kerberos (GSSAPI)"),
            ),
            default="NONE",
            advanced=True,
        ),
        SchemaField(
            name="kerberos_service_name",
            label="Kerberos Service Name",
            placeholder="hive",
            required=False,
            advanced=True,
            visible_when=lambda v: v.get("auth_mechanism") == "KERBEROS",
        ),
    )
    + SSH_FIELDS,
    default_port="10000",
    requires_auth=False,
)
