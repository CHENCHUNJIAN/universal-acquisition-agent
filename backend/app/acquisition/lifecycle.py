import importlib.util
import os
import subprocess
import sys
from time import perf_counter
from pathlib import Path

from app.acquisition.schemas import ProviderActionResult, ProviderConfig, ProviderHealthRecord, ProviderTestResult, utc_now
from app.acquisition.tool_diagnostics import TOOL_DEFINITIONS, diagnose_tool_provider, is_tool_provider


API_PROVIDER_ENV = {
    "tavily": ["TAVILY_API_KEY"],
    "serpapi": ["SERPAPI_API_KEY"],
    "newsapi": ["NEWSAPI_API_KEY"],
    "alpha_vantage": ["ALPHA_VANTAGE_API_KEY"],
    "firecrawl": ["FIRECRAWL_API_KEY"],
}

INSTALL_PACKAGES = {
    "scrapy": ["scrapy"],
    "scrapling": ["scrapling", "curl_cffi"],
    "crawl4ai": ["crawl4ai"],
    "browser_use": ["browser-use"],
    "playwright": ["playwright"],
}


def actionable_message(provider: ProviderConfig) -> str:
    return (
        f"Provider: {provider.name}\n"
        f"Status: {provider.lifecycle_state}\n\n"
        f"{_next_action(provider)}"
    )


def _next_action(provider: ProviderConfig) -> str:
    if provider.lifecycle_state == "API_KEY_REQUIRED":
        return "Please configure an API key."
    if provider.lifecycle_state == "NOT_INSTALLED":
        return "Please install the provider dependency or configure its runtime."
    if provider.lifecycle_state == "CONFIGURATION_REQUIRED":
        return "Please complete provider configuration."
    if provider.lifecycle_state == "AUTHENTICATION_FAILED":
        return "Please verify credentials and provider permissions."
    if provider.lifecycle_state == "HEALTH_CHECK_FAILED":
        return provider.validation_message or provider.last_error or "Provider health check failed. Review diagnostics and provider configuration."
    if provider.lifecycle_state == "INSTALLED":
        return "Please run one-click validation to move this provider to READY."
    return "Provider is ready."


def refresh_lifecycle(provider: ProviderConfig) -> ProviderConfig:
    provider.fake_mode = False
    required_env_vars = provider.required_env_vars or API_PROVIDER_ENV.get(provider.provider_id, [])
    provider.required_env_vars = required_env_vars

    if provider.provider_type == "fake":
        provider.installed = True
        provider.api_key_configured = True
        provider.lifecycle_state = "READY"
        provider.health_status = "ready"
        provider.validation_message = "Developer testing fake provider is ready."
        return provider

    if is_tool_provider(provider.provider_id):
        module_name = TOOL_DEFINITIONS[provider.provider_id]["module"]
        provider.installed = importlib.util.find_spec(module_name) is not None
        provider.api_key_configured = True
        if provider.installed and provider.provider_id == "scrapling":
            try:
                import scrapling
                from scrapling import Fetcher  # noqa: F401

                provider.version = getattr(scrapling, "__version__", provider.version)
            except Exception as exc:
                provider.installed = False
                provider.lifecycle_state = "NOT_INSTALLED"
                provider.health_status = "not_installed"
                provider.validation_message = f"Scrapling dependency is incomplete: {exc}"
                return provider
        if not provider.installed:
            provider.lifecycle_state = "NOT_INSTALLED"
            provider.health_status = "not_installed"
            provider.validation_message = f"Python module '{module_name}' is not installed."
            return provider
        if provider.lifecycle_state != "READY":
            provider.lifecycle_state = "INSTALLED"
            provider.health_status = "installed"
            provider.validation_message = "Dependency is installed. Run validation to mark provider READY."
        return provider

    if required_env_vars:
        provider.installed = True
        provider.api_key_configured = all(bool(os.getenv(name)) for name in required_env_vars)
        if not provider.api_key_configured:
            provider.lifecycle_state = "API_KEY_REQUIRED"
            provider.health_status = "api_key_required"
            provider.validation_message = f"Missing environment variable: {', '.join(required_env_vars)}"
            return provider

    if provider.provider_type in {"custom_api", "custom_search", "data_api"} and not required_env_vars:
        provider.installed = bool(provider.base_url)
        provider.api_key_configured = provider.auth_type == "none" or bool(provider.headers)
        if not provider.base_url:
            provider.lifecycle_state = "CONFIGURATION_REQUIRED"
            provider.health_status = "configuration_required"
            provider.validation_message = "Base URL is required."
            return provider

    if provider.provider_id in {"sec_edgar", "browser_use", "youtube", "podcast"}:
        provider.installed = bool(provider.base_url)
        provider.api_key_configured = True
        if not provider.base_url:
            provider.lifecycle_state = "CONFIGURATION_REQUIRED"
            provider.health_status = "configuration_required"
            provider.validation_message = "Provider connector endpoint or configuration is required."
            return provider

    if provider.lifecycle_state not in {"READY", "AUTHENTICATION_FAILED", "HEALTH_CHECK_FAILED"}:
        provider.lifecycle_state = "INSTALLED"
        provider.health_status = "installed"
        provider.validation_message = "Run one-click validation to mark provider READY."
    return provider


async def validate_provider(provider, config: ProviderConfig) -> ProviderTestResult:
    start = perf_counter()
    config = refresh_lifecycle(config)
    if is_tool_provider(config.provider_id):
        result = diagnose_tool_provider(config)
        latency = int((perf_counter() - start) * 1000)
        config.latency_ms = latency
        config.installed = bool(result.package_installed)
        config.version = result.package_version
        config.lifecycle_state = result.status
        config.health_status = "ready" if result.ok else result.status.lower()
        config.last_error = result.stderr or result.import_error
        config.validation_message = result.message
        if result.ok:
            config.last_success = utc_now()
        else:
            config.last_failure = utc_now()
        result.latency_ms = latency
        return result

    if config.lifecycle_state in {"API_KEY_REQUIRED", "NOT_INSTALLED", "CONFIGURATION_REQUIRED"}:
        latency = int((perf_counter() - start) * 1000)
        config.latency_ms = latency
        config.last_failure = utc_now()
        return ProviderTestResult(
            provider_id=config.provider_id,
            ok=False,
            status=config.lifecycle_state,
            message=actionable_message(config),
            latency_ms=latency,
        )

    result = await provider.test()
    latency = int((perf_counter() - start) * 1000)
    config.latency_ms = latency
    if result.ok:
        config.lifecycle_state = "READY"
        config.health_status = "ready"
        config.last_success = utc_now()
        config.last_error = None
        config.validation_message = "Provider validation completed successfully."
        return ProviderTestResult(
            provider_id=config.provider_id,
            ok=True,
            status="READY",
            message="Provider is READY.",
            latency_ms=latency,
        )
    config.lifecycle_state = "HEALTH_CHECK_FAILED"
    config.health_status = "failed"
    config.last_failure = utc_now()
    config.last_error = result.message
    config.validation_message = result.message
    return ProviderTestResult(
        provider_id=config.provider_id,
        ok=False,
        status=config.lifecycle_state,
        message=actionable_message(config),
        latency_ms=latency,
    )


def health_record(provider: ProviderConfig) -> ProviderHealthRecord:
    provider = refresh_lifecycle(provider)
    return ProviderHealthRecord(
        provider_id=provider.provider_id,
        name=provider.name,
        installed=provider.installed,
        version=provider.version,
        api_key="configured" if provider.api_key_configured else "missing",
        health=provider.health_status,
        lifecycle_state=provider.lifecycle_state,
        quota=provider.quota or provider.quota_info or provider.rate_limit_info,
        last_success=provider.last_success,
        last_failure=provider.last_failure,
        latency_ms=provider.latency_ms,
        actionable_message=actionable_message(provider),
    )


def _default_env_path() -> Path:
    cwd = Path.cwd()
    if cwd.name == "backend":
        return cwd.parent / ".env"
    return cwd / ".env"


def save_provider_api_key(provider: ProviderConfig, api_key: str, env_path: Path | None = None) -> ProviderActionResult:
    env_vars = provider.required_env_vars or API_PROVIDER_ENV.get(provider.provider_id, [])
    if len(env_vars) != 1:
        return ProviderActionResult(
            provider_id=provider.provider_id,
            ok=False,
            status="CONFIGURATION_REQUIRED",
            message="This provider does not have a single API key environment variable.",
        )
    if not api_key.strip():
        return ProviderActionResult(
            provider_id=provider.provider_id,
            ok=False,
            status="API_KEY_REQUIRED",
            message="API key cannot be empty.",
        )
    key_name = env_vars[0]
    target = env_path or _default_env_path()
    lines = []
    if target.exists():
        lines = target.read_text(encoding="utf-8").splitlines()
    replaced = False
    new_lines = []
    for line in lines:
        if line.startswith(f"{key_name}="):
            new_lines.append(f"{key_name}={api_key.strip()}")
            replaced = True
        else:
            new_lines.append(line)
    if not replaced:
        new_lines.append(f"{key_name}={api_key.strip()}")
    target.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    os.environ[key_name] = api_key.strip()
    provider.api_key_configured = True
    provider.lifecycle_state = "INSTALLED"
    provider.health_status = "installed"
    provider.validation_message = "API key was saved. Run validation to check provider health."
    return ProviderActionResult(
        provider_id=provider.provider_id,
        ok=True,
        status=provider.lifecycle_state,
        message="API key saved securely to local environment file. Run one-click validation next.",
    )


def install_provider_dependency(provider: ProviderConfig, confirm: bool) -> ProviderActionResult:
    packages = INSTALL_PACKAGES.get(provider.provider_id)
    if not packages:
        return ProviderActionResult(
            provider_id=provider.provider_id,
            ok=False,
            status="CONFIGURATION_REQUIRED",
            message="Automatic installation is only available for whitelisted built-in Python tool providers.",
        )
    if not confirm:
        return ProviderActionResult(
            provider_id=provider.provider_id,
            ok=False,
            status="CONFIRMATION_REQUIRED",
            message=f"Confirm installation for: {', '.join(packages)}",
        )
    command = [sys.executable, "-m", "pip", "install", *packages]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=300, check=False)
    output = "\n".join(part for part in [completed.stdout, completed.stderr] if part)
    refresh_lifecycle(provider)
    ok = completed.returncode == 0
    if ok:
        provider.installed = True
        provider.lifecycle_state = "INSTALLED"
        provider.health_status = "installed"
        provider.validation_message = "Dependency installed. Run validation to move provider to READY."
    else:
        provider.lifecycle_state = "NOT_INSTALLED"
        provider.health_status = "not_installed"
        provider.last_error = output[-1000:] if output else "Installation failed."
    return ProviderActionResult(
        provider_id=provider.provider_id,
        ok=ok,
        status=provider.lifecycle_state,
        message="Installation completed. Run one-click validation next." if ok else "Installation failed.",
        output=output[-4000:] if output else None,
    )
