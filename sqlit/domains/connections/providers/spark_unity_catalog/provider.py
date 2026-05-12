"""Provider registration for Apache Spark + OSS Unity Catalog."""

from sqlit.domains.connections.providers.adapter_provider import build_adapter_provider
from sqlit.domains.connections.providers.catalog import register_provider
from sqlit.domains.connections.providers.model import DatabaseProvider, ProviderSpec
from sqlit.domains.connections.providers.spark_unity_catalog.schema import SCHEMA


def _provider_factory(spec: ProviderSpec) -> DatabaseProvider:
    from sqlit.domains.connections.providers.spark_unity_catalog.adapter import SparkUnityCatalogAdapter

    return build_adapter_provider(spec, SCHEMA, SparkUnityCatalogAdapter())


SPEC = ProviderSpec(
    db_type="spark_unity_catalog",
    display_name="Spark + Unity Catalog",
    schema_path=("sqlit.domains.connections.providers.spark_unity_catalog.schema", "SCHEMA"),
    supports_ssh=True,
    is_file_based=False,
    has_advanced_auth=True,
    default_port="10000",
    requires_auth=False,
    badge_label="Spark UC",
    url_schemes=("spark+uc",),
    provider_factory=_provider_factory,
)

register_provider(SPEC)
