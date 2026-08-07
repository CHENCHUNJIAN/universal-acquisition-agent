from app.acquisition.connectors import create_connector
from app.acquisition.base import BaseProvider
from app.acquisition.providers.common import RealProvider
from app.acquisition.schemas import ProviderConfig


BLOCKED_PRODUCT_EXECUTION = {
    "browser_use": "Browser Use has validation diagnostics, but browser-agent execution is not enabled in Product API.",
}

SETUP_STATES = {
    "API_KEY_REQUIRED",
    "CONFIGURATION_REQUIRED",
    "NOT_INSTALLED",
    "AUTHENTICATION_FAILED",
    "HEALTH_CHECK_FAILED",
    "BROWSER_RUNTIME_REQUIRED",
    "QUOTA_EXCEEDED",
    "RATE_LIMITED",
    "VALIDATION_EXPIRED",
    "INSTALLED",
}


def provider_readiness(provider: ProviderConfig, task_type: str) -> tuple[bool, str, dict]:
    diagnostics = {
        "provider_id": provider.provider_id,
        "task_type": task_type,
        "provider_lifecycle_state": provider.lifecycle_state,
        "product_ready_gate": True,
    }
    if provider.fake_mode or provider.provider_type == "fake":
        return False, "Developer fake providers are not eligible for Product API execution.", diagnostics
    if not provider.enabled:
        return False, "Provider is disabled.", diagnostics
    if task_type not in provider.supported_task_types:
        diagnostics["supported_task_types"] = provider.supported_task_types
        return False, f"Provider does not support task_type {task_type}.", diagnostics
    if provider.lifecycle_state != "READY":
        reason = f"Provider lifecycle_state is {provider.lifecycle_state}, not READY."
        diagnostics["setup_required"] = provider.lifecycle_state in SETUP_STATES
        return False, reason, diagnostics
    if provider.provider_id in BLOCKED_PRODUCT_EXECUTION:
        return False, BLOCKED_PRODUCT_EXECUTION[provider.provider_id], diagnostics
    if not has_real_execute_capability(provider):
        return False, "Provider has no real execute/acquire implementation for Product API.", diagnostics
    return True, "Provider is Product-ready.", diagnostics


def is_provider_product_ready(provider: ProviderConfig | str, task_type: str) -> bool:
    if isinstance(provider, str):
        from app.acquisition.registry import registry

        try:
            provider = registry.get_provider(provider)
        except KeyError:
            return False
    ready, _, _ = provider_readiness(provider, task_type)
    return ready


def has_real_execute_capability(provider: ProviderConfig) -> bool:
    connector = create_connector(provider)
    execute = getattr(connector.__class__, "execute", None)
    if execute is not None and execute is not BaseProvider.execute:
        return True
    acquire = getattr(connector.__class__, "acquire", None)
    if acquire is None:
        return False
    return acquire is not RealProvider.acquire
