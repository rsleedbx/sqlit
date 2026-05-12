"""Provider registration for Apache Spark."""

from sqlit.domains.connections.providers.adapter_provider import build_adapter_provider
from sqlit.domains.connections.providers.catalog import register_provider
from sqlit.domains.connections.providers.model import DatabaseProvider, ProviderSpec
from sqlit.domains.connections.providers.spark.schema import SCHEMA


def _provider_factory(spec: ProviderSpec) -> DatabaseProvider:
    from sqlit.domains.connections.providers.spark.adapter import SparkAdapter

    return build_adapter_provider(spec, SCHEMA, SparkAdapter())


SPEC = ProviderSpec(
    db_type="spark",
    display_name="Apache Spark",
    schema_path=("sqlit.domains.connections.providers.spark.schema", "SCHEMA"),
    supports_ssh=True,
    is_file_based=False,
    has_advanced_auth=True,
    default_port="10000",
    requires_auth=False,
    badge_label="Spark",
    url_schemes=("spark",),
    provider_factory=_provider_factory,
)

register_provider(SPEC)
