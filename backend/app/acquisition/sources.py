from typing import Any

from pydantic import BaseModel, Field

from app.acquisition.lifecycle import health_record, validate_provider
from app.acquisition.provider_factory import create_provider
from app.acquisition.registry import registry


SOURCE_CATEGORY_BY_TYPE = {
    "search_api": "AI",
    "data_api": "Financial",
    "open_source_tool": "Developer",
    "crawl_api": "Developer",
    "browser": "Developer",
    "custom_api": "Enterprise",
    "custom_search": "Enterprise",
    "media": "Media",
}


class SourceCatalogItem(BaseModel):
    source_id: str
    name: str
    category: str
    provider_type: str
    connector_type: str | None = None
    authentication_type: str
    configuration_status: str
    provider_lifecycle_state: str
    health_status: str
    documentation_url: str | None = None
    enabled: bool = True
    supported_intents: list[str] = Field(default_factory=list)
    supported_capabilities: list[str] = Field(default_factory=list)
    reliability_level: str = "C"
    cost_profile: dict[str, Any] = Field(default_factory=dict)
    quota_status: dict[str, Any] = Field(default_factory=dict)
    latency: dict[str, Any] = Field(default_factory=dict)
    authentication_state: str = "not_required"
    priority: int = 100
    setup_required: bool = False
    actionable_message: str | None = None


def list_sources() -> list[SourceCatalogItem]:
    return [source_from_provider(provider) for provider in registry.list_providers(masked=False)]


def get_source(source_id: str) -> SourceCatalogItem:
    return source_from_provider(registry.get_provider(source_id).model_dump())


def source_from_provider(provider: dict[str, Any]) -> SourceCatalogItem:
    record = health_record(registry.get_provider(provider["provider_id"]))
    lifecycle = provider.get("lifecycle_state", "CONFIGURATION_REQUIRED")
    category = provider.get("metadata", {}).get("source_category") or SOURCE_CATEGORY_BY_TYPE.get(provider.get("provider_type"), "Developer")
    return SourceCatalogItem(
        source_id=provider["provider_id"],
        name=provider["name"],
        category=category,
        provider_type=provider.get("provider_type", "custom"),
        connector_type=provider.get("metadata", {}).get("connector_type"),
        authentication_type=provider.get("auth_type", "none"),
        configuration_status="ready" if lifecycle == "READY" else "setup_required",
        provider_lifecycle_state=lifecycle,
        health_status=provider.get("health_status", "unknown"),
        documentation_url=provider.get("metadata", {}).get("documentation_url"),
        enabled=provider.get("enabled", True),
        supported_intents=provider.get("supported_intents") or provider.get("metadata", {}).get("supported_intents", []),
        supported_capabilities=provider.get("supported_capabilities") or provider.get("supported_task_types", []),
        reliability_level=provider.get("reliability_level", "C"),
        cost_profile=provider.get("cost_profile", {}),
        quota_status=provider.get("quota_config") or provider.get("quota") or provider.get("quota_info", {}),
        latency=provider.get("latency_profile") or {"latency_ms": provider.get("latency_ms")},
        authentication_state="configured" if provider.get("api_key_configured") else ("required" if provider.get("auth_required") or provider.get("required_env_vars") else "not_required"),
        priority=provider.get("priority", 100),
        setup_required=lifecycle != "READY",
        actionable_message=record.actionable_message,
    )


def configure_source(source_id: str, payload: dict[str, Any]) -> SourceCatalogItem:
    provider = registry.get_provider(source_id)
    if "enabled" in payload:
        provider.enabled = bool(payload["enabled"])
    if "priority" in payload:
        provider.priority = int(payload["priority"])
    if "supported_intents" in payload:
        provider.supported_intents = payload["supported_intents"]
    if "supported_capabilities" in payload:
        provider.supported_capabilities = payload["supported_capabilities"]
    if "reliability_level" in payload:
        provider.reliability_level = payload["reliability_level"]
    if "cost_profile" in payload:
        provider.cost_profile = payload["cost_profile"]
    if "latency_profile" in payload:
        provider.latency_profile = payload["latency_profile"]
    if "documentation_url" in payload:
        provider.metadata["documentation_url"] = payload["documentation_url"]
    if "quota" in payload:
        provider.quota = payload["quota"]
    registry.upsert_provider(provider)
    return get_source(source_id)


async def test_source(source_id: str) -> dict:
    provider = registry.get_provider(source_id)
    instance = create_provider(provider)
    result = await validate_provider(instance, provider)
    registry.upsert_provider(provider)
    return result.model_dump()
