import importlib.util
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from time import perf_counter
from pathlib import Path

from app.acquisition.schemas import ProviderActionResult, ProviderConfig, ProviderConfigurationRequest, ProviderHealthRecord, ProviderTestResult, utc_now
from app.acquisition.tool_diagnostics import TOOL_DEFINITIONS, diagnose_tool_provider, is_tool_provider
from app.core.config import settings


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

API_PROVIDER_ENV_ALIASES = {
    "alpha_vantage": ["ALPHAVANTAGE_API_KEY"],
}

SEC_EDGAR_CONTACT_ENV = "SEC_EDGAR_CONTACT_EMAIL"
SEC_EDGAR_DEFAULT_EMAIL = "chenchunjian91@gmail.com"
PROVIDER_VALIDATION_TTL_HOURS = 24
PROVIDER_STATE_PATH = settings.storage_root / "config" / "provider_state.json"
STATE_FIELDS = {
    "lifecycle_state",
    "health_status",
    "last_success",
    "last_failure",
    "latency_ms",
    "diagnostics",
    "validation_expires_at",
    "config_hash",
    "last_error",
    "validation_message",
    "installed",
    "version",
    "api_key_configured",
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
        if provider.provider_id == "sec_edgar":
            return "Please configure a contact email for SEC EDGAR. The email is required in the User-Agent header."
        return "Please complete provider configuration."
    if provider.lifecycle_state == "AUTHENTICATION_FAILED":
        return "Please verify credentials and provider permissions."
    if provider.lifecycle_state in {"QUOTA_EXCEEDED", "RATE_LIMITED"}:
        return "Please check provider quota or wait for rate limit reset."
    if provider.lifecycle_state == "BROWSER_RUNTIME_REQUIRED":
        return "Please install browser runtime dependencies. For Playwright-based providers, run: python -m playwright install chromium"
    if provider.lifecycle_state == "VALIDATION_EXPIRED":
        return "Provider validation has expired. Product API can revalidate automatically, or you can click Revalidate."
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
        persisted = _apply_persisted_validation_state(provider)
        if persisted:
            return provider
        if provider.lifecycle_state != "READY":
            provider.lifecycle_state = "INSTALLED"
            provider.health_status = "installed"
            provider.validation_message = "Dependency is installed. Run validation to mark provider READY."
        return provider

    if required_env_vars:
        provider.installed = True
        provider.api_key_configured = _provider_env_configured(provider.provider_id, required_env_vars)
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

    if provider.provider_id == "sec_edgar":
        provider.installed = bool(provider.base_url)
        provider.api_key_configured = True
        if not provider.base_url:
            provider.lifecycle_state = "CONFIGURATION_REQUIRED"
            provider.health_status = "configuration_required"
            provider.validation_message = "SEC EDGAR endpoint configuration is required."
            return provider
        contact_email = sec_edgar_contact_email(provider)
        if not contact_email:
            provider.lifecycle_state = "CONFIGURATION_REQUIRED"
            provider.health_status = "configuration_required"
            provider.validation_message = "SEC EDGAR requires a contact email in the User-Agent header."
            return provider
        provider.headers = _with_sec_edgar_user_agent(provider.headers, contact_email)

    persisted = _apply_persisted_validation_state(provider)
    if persisted:
        return provider

    if provider.provider_id in {"browser_use", "youtube", "podcast"}:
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


def _provider_env_configured(provider_id: str, required_env_vars: list[str]) -> bool:
    if any(bool(_env_value(name)) for name in required_env_vars):
        return True
    aliases = API_PROVIDER_ENV_ALIASES.get(provider_id, [])
    return any(bool(_env_value(name)) for name in aliases)


async def validate_provider(provider, config: ProviderConfig) -> ProviderTestResult:
    start = perf_counter()
    config = refresh_lifecycle(config)
    if is_tool_provider(config.provider_id) and TOOL_DEFINITIONS[config.provider_id].get("runner_required", True):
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
        _persist_provider_state(config, result)
        result.latency_ms = latency
        return result

    if config.lifecycle_state in {"API_KEY_REQUIRED", "NOT_INSTALLED", "CONFIGURATION_REQUIRED"} and config.provider_id not in {"tavily", "firecrawl"}:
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

    result = await provider.validate()
    latency = int((perf_counter() - start) * 1000)
    config.latency_ms = latency
    if result.ok:
        config.lifecycle_state = "READY"
        config.health_status = "ready"
        config.last_success = utc_now()
        config.last_error = None
        config.validation_message = "Provider validation completed successfully."
        config.diagnostics = result.diagnostics
        _persist_provider_state(config, result)
        return ProviderTestResult(
            provider_id=config.provider_id,
            ok=True,
            status="READY",
            message=result.message or "Provider is READY.",
            latency_ms=latency,
            package_installed=result.package_installed,
            package_name=result.package_name,
            package_version=result.package_version,
            import_error=result.import_error,
            install_command=result.install_command,
            run_command=result.run_command,
            runner_exists=result.runner_exists,
            runner_path=result.runner_path,
            python_executable=result.python_executable,
            working_directory=result.working_directory,
            last_command=result.last_command,
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.exit_code,
            suggested_fix=result.suggested_fix,
            api_key_configured=result.api_key_configured,
            auth_type=result.auth_type,
            base_url=result.base_url,
            validation_endpoint=result.validation_endpoint,
            http_status=result.http_status,
            response_excerpt=result.response_excerpt,
            quota_status=result.quota_status,
            diagnostics=result.diagnostics,
        )
    failure_status = result.status if result.status in {
        "API_KEY_REQUIRED",
        "AUTHENTICATION_FAILED",
        "QUOTA_EXCEEDED",
        "RATE_LIMITED",
        "BROWSER_RUNTIME_REQUIRED",
        "HEALTH_CHECK_FAILED",
        "CONFIGURATION_REQUIRED",
        "NOT_INSTALLED",
    } else "HEALTH_CHECK_FAILED"
    if _should_preserve_ready_on_validation_failure(config, result, failure_status):
        _preserve_ready_state_after_transient_failure(config, result, latency)
        return ProviderTestResult(
            provider_id=config.provider_id,
            ok=False,
            status=failure_status,
            message=result.message,
            latency_ms=latency,
            package_installed=result.package_installed,
            package_name=result.package_name,
            package_version=result.package_version,
            import_error=result.import_error,
            install_command=result.install_command,
            run_command=result.run_command,
            runner_exists=result.runner_exists,
            runner_path=result.runner_path,
            python_executable=result.python_executable,
            working_directory=result.working_directory,
            last_command=result.last_command,
            stdout=result.stdout,
            stderr=result.stderr,
            exit_code=result.exit_code,
            suggested_fix=result.suggested_fix,
            api_key_configured=result.api_key_configured,
            auth_type=result.auth_type,
            base_url=result.base_url,
            validation_endpoint=result.validation_endpoint,
            http_status=result.http_status,
            response_excerpt=result.response_excerpt,
            quota_status=result.quota_status,
            diagnostics={
                **result.diagnostics,
                "ready_state_preserved": True,
                "preserve_reason": "transient validation failure while previous READY state is still valid",
            },
        )
    config.lifecycle_state = failure_status
    config.health_status = failure_status.lower()
    config.last_failure = utc_now()
    config.last_error = result.stderr or result.response_excerpt or result.message
    config.validation_message = result.message
    config.diagnostics = result.diagnostics
    _persist_provider_state(config, result)
    return ProviderTestResult(
        provider_id=config.provider_id,
        ok=False,
        status=failure_status,
        message=result.message,
        latency_ms=latency,
        package_installed=result.package_installed,
        package_name=result.package_name,
        package_version=result.package_version,
        import_error=result.import_error,
        install_command=result.install_command,
        run_command=result.run_command,
        runner_exists=result.runner_exists,
        runner_path=result.runner_path,
        python_executable=result.python_executable,
        working_directory=result.working_directory,
        last_command=result.last_command,
        stdout=result.stdout,
        stderr=result.stderr,
        exit_code=result.exit_code,
        suggested_fix=result.suggested_fix,
        api_key_configured=result.api_key_configured,
        auth_type=result.auth_type,
        base_url=result.base_url,
        validation_endpoint=result.validation_endpoint,
        http_status=result.http_status,
        response_excerpt=result.response_excerpt,
        quota_status=result.quota_status,
        diagnostics=result.diagnostics,
    )


def health_record(provider: ProviderConfig) -> ProviderHealthRecord:
    provider = refresh_lifecycle(provider)
    return ProviderHealthRecord(
        provider_id=provider.provider_id,
        name=provider.name,
        installed=provider.installed,
        version=provider.version,
        api_key="not_required" if not provider.auth_required else ("configured" if provider.api_key_configured else "missing"),
        health=provider.health_status,
        lifecycle_state=provider.lifecycle_state,
        quota=provider.quota or provider.quota_info or provider.rate_limit_info,
        last_success=provider.last_success,
        last_failure=provider.last_failure,
        latency_ms=provider.latency_ms,
        validation_expires_at=provider.validation_expires_at,
        seconds_until_expiry=_seconds_until(provider.validation_expires_at),
        last_error=provider.last_error,
        diagnostics=provider.diagnostics,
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
    _write_env_value(target, key_name, api_key.strip())
    os.environ[key_name] = api_key.strip()
    provider.api_key_configured = True
    provider.lifecycle_state = "INSTALLED"
    provider.health_status = "installed"
    provider.validation_message = "API key was saved. Run validation to check provider health."
    invalidate_provider_state(provider.provider_id)
    return ProviderActionResult(
        provider_id=provider.provider_id,
        ok=True,
        status=provider.lifecycle_state,
        message="API key saved securely to local environment file. Run one-click validation next.",
    )


def save_provider_contact_email(provider: ProviderConfig, contact_email: str, env_path: Path | None = None) -> ProviderActionResult:
    email = contact_email.strip()
    if provider.provider_id != "sec_edgar":
        return ProviderActionResult(
            provider_id=provider.provider_id,
            ok=False,
            status="CONFIGURATION_REQUIRED",
            message="This provider does not support contact email configuration.",
        )
    if not _looks_like_email(email):
        return ProviderActionResult(
            provider_id=provider.provider_id,
            ok=False,
            status="CONFIGURATION_REQUIRED",
            message="Contact email must be a valid email address.",
        )
    target = env_path or _default_env_path()
    _write_env_value(target, SEC_EDGAR_CONTACT_ENV, email)
    os.environ[SEC_EDGAR_CONTACT_ENV] = email
    provider.headers = _with_sec_edgar_user_agent(provider.headers, email)
    provider.metadata["contact_email"] = email
    provider.lifecycle_state = "INSTALLED"
    provider.health_status = "installed"
    provider.validation_message = "Contact email saved. Run validation to confirm SEC EDGAR access."
    invalidate_provider_state(provider.provider_id)
    return ProviderActionResult(
        provider_id=provider.provider_id,
        ok=True,
        status=provider.lifecycle_state,
        message="Contact email saved to local environment file. Run one-click validation next.",
    )


def save_provider_configuration(
    provider: ProviderConfig,
    request: ProviderConfigurationRequest,
    env_path: Path | None = None,
) -> ProviderActionResult:
    changed_fields: list[str] = []

    if request.api_key is not None and request.api_key.strip():
        api_key_result = save_provider_api_key(provider, request.api_key, env_path=env_path)
        if not api_key_result.ok:
            return api_key_result
        changed_fields.append("api_key")

    if request.contact_email is not None and request.contact_email.strip():
        contact_result = save_provider_contact_email(provider, request.contact_email, env_path=env_path)
        if not contact_result.ok:
            return contact_result
        changed_fields.append("contact_email")

    if request.base_url is not None:
        provider.base_url = request.base_url.strip() or None
        changed_fields.append("base_url")
    if request.method is not None:
        provider.method = request.method
        changed_fields.append("method")
    if request.auth_type is not None:
        provider.auth_type = request.auth_type
        changed_fields.append("auth_type")
    if request.headers is not None:
        provider.headers = {str(key): str(value) for key, value in request.headers.items()}
        changed_fields.append("headers")
    if request.query_params is not None:
        provider.query_params = request.query_params
        changed_fields.append("query_params")
    if request.body_template is not None:
        provider.body_template = request.body_template
        changed_fields.append("body_template")
    if request.health_check_config is not None:
        provider.health_check_config = request.health_check_config
        changed_fields.append("health_check_config")
    if request.timeout_seconds is not None:
        provider.timeout_seconds = max(1, request.timeout_seconds)
        changed_fields.append("timeout_seconds")
    if request.retry_count is not None:
        provider.retry_count = max(0, request.retry_count)
        changed_fields.append("retry_count")
    if request.run_command is not None:
        provider.run_command = request.run_command.strip() or None
        changed_fields.append("run_command")
    if request.working_directory is not None:
        provider.working_directory = request.working_directory.strip() or None
        changed_fields.append("working_directory")
    if request.environment is not None:
        provider.environment = {str(key): str(value) for key, value in request.environment.items()}
        changed_fields.append("environment")
    if request.metadata is not None:
        provider.metadata = {**provider.metadata, **request.metadata}
        changed_fields.append("metadata")

    if not changed_fields:
        return ProviderActionResult(
            provider_id=provider.provider_id,
            ok=False,
            status=provider.lifecycle_state,
            message="No provider configuration was supplied.",
        )

    invalidate_provider_state(provider.provider_id)
    provider.installed = bool(provider.installed or provider.base_url or provider.run_command or provider.required_env_vars)
    provider.lifecycle_state = "INSTALLED"
    provider.health_status = "installed"
    provider.validation_message = "Provider configuration saved. Run one-click validation next."
    provider.last_error = None
    provider.config_hash = config_hash(provider)
    return ProviderActionResult(
        provider_id=provider.provider_id,
        ok=True,
        status=provider.lifecycle_state,
        message=f"Provider configuration saved ({', '.join(changed_fields)}). Run one-click validation next.",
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


def sec_edgar_contact_email(provider: ProviderConfig) -> str | None:
    metadata_email = str(provider.metadata.get("contact_email") or "").strip()
    if _looks_like_email(metadata_email):
        return _normalize_email(metadata_email)
    env_email = os.getenv(SEC_EDGAR_CONTACT_ENV, "").strip()
    if _looks_like_email(env_email):
        return _normalize_email(env_email)
    user_agent = provider.headers.get("User-Agent", "")
    if "(" in user_agent and ")" in user_agent:
        candidate = user_agent.rsplit("(", 1)[-1].split(")", 1)[0].strip()
        if _looks_like_email(candidate):
            return _normalize_email(candidate)
    return None


def _with_sec_edgar_user_agent(headers: dict[str, str], contact_email: str) -> dict[str, str]:
    merged = dict(headers)
    merged["User-Agent"] = f"UIAP/1.0 {_normalize_email(contact_email)}"
    return merged


def _write_env_value(target: Path, key_name: str, value: str) -> None:
    lines = []
    if target.exists():
        lines = target.read_text(encoding="utf-8").splitlines()
    replaced = False
    new_lines = []
    for line in lines:
        if line.startswith(f"{key_name}="):
            new_lines.append(f"{key_name}={value}")
            replaced = True
        else:
            new_lines.append(line)
    if not replaced:
        new_lines.append(f"{key_name}={value}")
    target.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


def _looks_like_email(value: str) -> bool:
    return "@" in value and "." in value.split("@", 1)[-1]


def _normalize_email(value: str) -> str:
    return value.replace("@gmain.com", "@gmail.com").strip()


def config_hash(provider: ProviderConfig) -> str:
    payload = provider.model_dump(mode="json")
    for field in STATE_FIELDS:
        payload.pop(field, None)
    payload.pop("last_error", None)
    secret_names = [*(provider.required_env_vars or API_PROVIDER_ENV.get(provider.provider_id, [])), *API_PROVIDER_ENV_ALIASES.get(provider.provider_id, [])]
    secret_fingerprints = {
        name: hashlib.sha256(value.encode("utf-8")).hexdigest()
        for name in sorted(set(secret_names))
        if (value := _env_value(name))
    }
    if secret_fingerprints:
        payload["_secret_fingerprints"] = secret_fingerprints
    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def validation_expiry(now: datetime | None = None) -> str:
    current = now or datetime.now(timezone.utc)
    return (current + timedelta(hours=PROVIDER_VALIDATION_TTL_HOURS)).isoformat()


def invalidate_provider_state(provider_id: str) -> None:
    state = _load_provider_state()
    if provider_id in state:
        del state[provider_id]
        _save_provider_state(state)


def _apply_persisted_validation_state(provider: ProviderConfig) -> bool:
    state = _load_provider_state().get(provider.provider_id)
    if not state:
        provider.config_hash = config_hash(provider)
        return False
    current_hash = config_hash(provider)
    previous_provider_hash = provider.config_hash
    provider.config_hash = current_hash
    if state.get("config_hash") != current_hash:
        if _provider_has_valid_ready_snapshot(provider, previous_provider_hash, current_hash):
            _migrate_ready_snapshot_state(provider, current_hash)
            return True
        if _state_has_compatible_ready_validation(provider, state):
            _restore_ready_state_from_persisted_validation(provider, state, current_hash)
            return True
        provider.lifecycle_state = "INSTALLED"
        provider.health_status = "installed"
        provider.validation_message = "Provider configuration changed. Revalidate to refresh readiness."
        provider.validation_expires_at = None
        return False

    expires_at = str(state.get("validation_expires_at") or "")
    provider.validation_expires_at = expires_at or None
    provider.last_success = state.get("last_success")
    provider.last_failure = state.get("last_failure")
    provider.latency_ms = state.get("latency_ms")
    provider.last_error = state.get("last_error")
    provider.diagnostics = state.get("diagnostics") or {}
    provider.validation_message = state.get("validation_message") or provider.validation_message
    if state.get("version"):
        provider.version = state.get("version")

    lifecycle_state = str(state.get("lifecycle_state") or provider.lifecycle_state)
    if lifecycle_state == "READY":
        provider.lifecycle_state = "READY"
        provider.health_status = "ready"
        return True

    if lifecycle_state in {
        "AUTHENTICATION_FAILED",
        "HEALTH_CHECK_FAILED",
        "BROWSER_RUNTIME_REQUIRED",
        "QUOTA_EXCEEDED",
        "RATE_LIMITED",
        "CONFIGURATION_REQUIRED",
        "NOT_INSTALLED",
    }:
        provider.lifecycle_state = lifecycle_state
        provider.health_status = str(state.get("health_status") or lifecycle_state.lower())
        return True
    return False


def _persist_provider_state(provider: ProviderConfig, result: ProviderTestResult) -> None:
    provider.config_hash = config_hash(provider)
    provider.validation_expires_at = validation_expiry() if result.ok else None
    provider.diagnostics = result.diagnostics
    state = _load_provider_state()
    state[provider.provider_id] = {
        "provider_id": provider.provider_id,
        "lifecycle_state": provider.lifecycle_state,
        "health_status": provider.health_status,
        "last_success": provider.last_success,
        "last_failure": provider.last_failure,
        "latency_ms": provider.latency_ms,
        "diagnostics": result.diagnostics,
        "validation_expires_at": provider.validation_expires_at,
        "config_hash": provider.config_hash,
        "last_error": provider.last_error,
        "validation_message": provider.validation_message,
        "version": provider.version or result.package_version,
    }
    persist_error = _try_save_provider_state(state)
    if persist_error:
        provider.diagnostics = {
            **(provider.diagnostics or {}),
            "provider_state_persist_error": persist_error,
        }
        result.diagnostics = {
            **(result.diagnostics or {}),
            "provider_state_persist_error": persist_error,
        }


def _provider_has_valid_ready_snapshot(
    provider: ProviderConfig,
    previous_provider_hash: str | None,
    current_hash: str,
) -> bool:
    if provider.lifecycle_state != "READY":
        return False
    if not provider.last_success:
        return False
    return True


def _migrate_ready_snapshot_state(provider: ProviderConfig, current_hash: str) -> None:
    provider.lifecycle_state = "READY"
    provider.health_status = "ready"
    provider.config_hash = current_hash
    provider.diagnostics = provider.diagnostics or {}
    state = _load_provider_state()
    state[provider.provider_id] = {
        "provider_id": provider.provider_id,
        "lifecycle_state": provider.lifecycle_state,
        "health_status": provider.health_status,
        "last_success": provider.last_success,
        "last_failure": provider.last_failure,
        "latency_ms": provider.latency_ms,
        "diagnostics": provider.diagnostics,
        "validation_expires_at": provider.validation_expires_at,
        "config_hash": current_hash,
        "last_error": provider.last_error,
        "validation_message": provider.validation_message,
        "version": provider.version,
    }
    persist_error = _try_save_provider_state(state)
    if persist_error:
        provider.diagnostics = {
            **(provider.diagnostics or {}),
            "provider_state_persist_error": persist_error,
        }


def _state_has_compatible_ready_validation(provider: ProviderConfig, state: dict) -> bool:
    if state.get("lifecycle_state") != "READY":
        return False
    if not state.get("last_success"):
        return False
    diagnostics = state.get("diagnostics") or {}
    diagnostic_base_url = diagnostics.get("base_url")
    validation_endpoint = diagnostics.get("validation_endpoint")
    if provider.base_url and not diagnostic_base_url and not validation_endpoint:
        return False
    if diagnostic_base_url and provider.base_url and diagnostic_base_url != provider.base_url:
        return False
    if validation_endpoint and provider.base_url and validation_endpoint != provider.base_url:
        return False
    return True


def _restore_ready_state_from_persisted_validation(provider: ProviderConfig, state: dict, current_hash: str) -> None:
    provider.lifecycle_state = "READY"
    provider.health_status = "ready"
    provider.last_success = state.get("last_success")
    provider.last_failure = state.get("last_failure")
    provider.latency_ms = state.get("latency_ms")
    provider.diagnostics = state.get("diagnostics") or {}
    provider.validation_expires_at = state.get("validation_expires_at")
    provider.last_error = state.get("last_error")
    provider.validation_message = state.get("validation_message") or "Provider validation completed successfully."
    provider.config_hash = current_hash
    if state.get("version"):
        provider.version = state.get("version")
    migrated = dict(state)
    migrated["config_hash"] = current_hash
    migrated["lifecycle_state"] = "READY"
    migrated["health_status"] = "ready"
    provider_state = _load_provider_state()
    provider_state[provider.provider_id] = migrated
    persist_error = _try_save_provider_state(provider_state)
    if persist_error:
        provider.diagnostics = {
            **(provider.diagnostics or {}),
            "provider_state_persist_error": persist_error,
        }


def _should_preserve_ready_on_validation_failure(
    provider: ProviderConfig,
    result: ProviderTestResult,
    failure_status: str,
) -> bool:
    if failure_status != "HEALTH_CHECK_FAILED":
        return False
    if result.http_status is not None:
        return False
    diagnostics = result.diagnostics or {}
    if diagnostics.get("http_status") is not None:
        return False
    state = _load_provider_state().get(provider.provider_id)
    if not state or state.get("lifecycle_state") != "READY":
        return False
    if state.get("config_hash") != config_hash(provider):
        return False
    return True


def _preserve_ready_state_after_transient_failure(
    provider: ProviderConfig,
    result: ProviderTestResult,
    latency: int,
) -> None:
    state = _load_provider_state()
    previous = dict(state.get(provider.provider_id) or {})
    now = utc_now()
    diagnostics = {
        **(previous.get("diagnostics") or {}),
        "last_validation_failure": {
            "status": result.status,
            "message": result.message,
            "stderr": result.stderr,
            "diagnostics": result.diagnostics,
            "latency_ms": latency,
            "failed_at": now,
        },
        "ready_state_preserved": True,
    }
    previous.update(
        {
            "provider_id": provider.provider_id,
            "lifecycle_state": "READY",
            "health_status": "ready",
            "last_failure": now,
            "latency_ms": latency,
            "diagnostics": diagnostics,
            "last_error": result.stderr or result.response_excerpt or result.message,
            "validation_message": "Previous READY state preserved after transient validation failure.",
            "config_hash": config_hash(provider),
        }
    )
    state[provider.provider_id] = previous
    persist_error = _try_save_provider_state(state)
    provider.lifecycle_state = "READY"
    provider.health_status = "ready"
    provider.last_success = previous.get("last_success")
    provider.last_failure = now
    provider.latency_ms = latency
    provider.last_error = previous.get("last_error")
    provider.validation_message = previous["validation_message"]
    provider.validation_expires_at = previous.get("validation_expires_at")
    provider.config_hash = previous.get("config_hash")
    provider.diagnostics = {
        **diagnostics,
        **({"provider_state_persist_error": persist_error} if persist_error else {}),
    }


def _load_provider_state() -> dict:
    if not PROVIDER_STATE_PATH.exists():
        return {}
    try:
        data = json.loads(PROVIDER_STATE_PATH.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_provider_state(state: dict) -> None:
    PROVIDER_STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    PROVIDER_STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")


def _try_save_provider_state(state: dict) -> str | None:
    try:
        _save_provider_state(state)
    except OSError as exc:
        message = str(exc) or repr(exc)
        return f"{type(exc).__name__}: {message}"
    return None


def _parse_datetime(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _is_future(value: str | None) -> bool:
    parsed = _parse_datetime(value)
    return bool(parsed and parsed > datetime.now(timezone.utc))


def _seconds_until(value: str | None) -> int | None:
    parsed = _parse_datetime(value)
    if not parsed:
        return None
    return int((parsed - datetime.now(timezone.utc)).total_seconds())


def _env_value(name: str) -> str | None:
    value = os.getenv(name)
    if value:
        return value
    env_path = _default_env_path()
    if not env_path.exists():
        return None
    prefix = f"{name}="
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or not stripped.startswith(prefix):
                continue
            raw = stripped.split("=", 1)[1].strip()
            if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in {"'", '"'}:
                raw = raw[1:-1]
            return raw
    except OSError:
        return None
    return None
