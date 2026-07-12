from pathlib import Path
from types import ModuleType, SimpleNamespace

from fastapi.testclient import TestClient

from app.acquisition.lifecycle import config_hash, save_provider_api_key, save_provider_configuration, save_provider_contact_email, sec_edgar_contact_email, validate_provider, validation_expiry
from app.acquisition.providers.data_api.alphavantage_provider import AlphaVantageProvider
from app.acquisition.providers.data_api.newsapi_provider import NewsApiProvider
from app.acquisition.providers.data_api.sec_edgar_provider import SecEdgarProvider
from app.acquisition.providers.browser.browser_use_provider import BrowserUseProvider
from app.acquisition.providers.crawl.crawl4ai_provider import Crawl4AiProvider
from app.acquisition.providers.crawl.firecrawl_provider import FirecrawlProvider
from app.acquisition.registry import ProviderRegistry, registry
from app.acquisition.schemas import ProviderConfig, ProviderConfigurationRequest
from app.acquisition.tool_diagnostics import diagnose_tool_provider
from app.acquisition.providers.search.tavily_provider import TavilyProvider
from app.core.config import LEGACY_BACKEND_STORAGE_ROOT, settings
from app.main import app


client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_provider_list_and_custom_provider() -> None:
    response = client.get("/api/providers")
    assert response.status_code == 200
    assert any(provider["provider_id"] == "tavily" for provider in response.json())

    payload = {
        "provider_id": "test_custom_api",
        "name": "Test Custom API",
        "provider_type": "custom_api",
        "enabled": True,
        "priority": 30,
        "supported_task_types": ["custom_api_fetch", "news_search"],
        "auth_type": "none",
        "base_url": "https://example.com/api",
        "method": "GET",
        "fake_mode": False,
    }
    create_response = client.post("/api/providers", json=payload)
    assert create_response.status_code == 200
    assert create_response.json()["provider_id"] == "test_custom_api"
    assert create_response.json()["fake_mode"] is False


def test_public_acquire_requires_ready_real_provider(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", tmp_path / "provider_state.json")
    monkeypatch.setattr("app.acquisition.lifecycle._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)
    response = client.post(
        "/api/acquire",
        json={
            "task_type": "news_search",
            "query": "OpenAI enterprise strategy 2026",
            "max_results": 1,
            "preferred_providers": ["newsapi"],
            "fallback_enabled": False,
            "save_raw": True,
            "save_html": True,
            "save_markdown": True,
            "output_formats": ["json", "markdown", "html"],
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "setup_required"
    assert payload["items"] == []
    assert "Provider: NewsAPI" in payload["errors"][0]
    assert "Status: API_KEY_REQUIRED" in payload["errors"][0]
    assert "Please configure an API key." in payload["errors"][0]
    assert any(entry["status"] == "setup_required" for entry in payload["execution_trace"])
    assert any(entry.get("skipped_provider_id") == "newsapi" for entry in payload["execution_trace"])


def test_infrastructure_fake_acquire_and_exports() -> None:
    response = client.post(
        "/api/developer/testing/fake-providers/acquire",
        json={
            "task_type": "web_search",
            "query": "OpenAI enterprise strategy 2026",
            "max_results": 2,
            "save_raw": True,
            "save_html": True,
            "save_markdown": True,
            "output_formats": ["json", "markdown", "html"],
        },
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "completed"
    item = payload["items"][0]
    assert item["original_url"]
    assert item["raw_file_path"]
    assert item["citation"]["retrieved_at"]
    assert item["metadata"]["fake_mode"] is True
    assert {output["format"] for output in payload["outputs"]} >= {"json", "markdown", "html"}


def test_infrastructure_fake_url_crawl_accepts_depth() -> None:
    response = client.post(
        "/api/developer/testing/fake-providers/acquire",
        json={
            "task_type": "web_crawl",
            "urls": ["https://example.com/report"],
            "max_depth": 2,
            "max_results": 1,
            "preferred_providers": ["crawl4ai"],
            "output_formats": ["json"],
        },
    )
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["original_url"] == "https://example.com/report"
    assert item["metadata"]["max_depth"] == 2


def test_provider_health_dashboard_data(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", tmp_path / "provider_state.json")
    monkeypatch.setattr("app.acquisition.lifecycle._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)
    response = client.get("/api/providers/health")
    assert response.status_code == 200
    records = response.json()
    newsapi = next(record for record in records if record["provider_id"] == "newsapi")
    assert newsapi["lifecycle_state"] in {"API_KEY_REQUIRED", "READY", "HEALTH_CHECK_FAILED"}
    assert "Provider: NewsAPI" in newsapi["actionable_message"]


def test_api_key_save_uses_env_file_without_returning_secret(tmp_path) -> None:
    provider = ProviderConfig(
        provider_id="example_key_provider",
        name="Example Key Provider",
        provider_type="search_api",
        required_env_vars=["EXAMPLE_PROVIDER_API_KEY"],
    )
    env_path = tmp_path / ".env"
    result = save_provider_api_key(provider, "secret-test-key", env_path=env_path)
    assert result.ok is True
    assert "secret-test-key" not in result.model_dump_json()
    assert "EXAMPLE_PROVIDER_API_KEY=secret-test-key" in env_path.read_text(encoding="utf-8")


def test_sec_edgar_contact_email_save_updates_user_agent(tmp_path) -> None:
    provider = ProviderConfig(
        provider_id="sec_edgar",
        name="SEC EDGAR",
        provider_type="data_api",
        base_url="https://data.sec.gov/submissions/CIK0000320193.json",
    )
    env_path = tmp_path / ".env"
    result = save_provider_contact_email(provider, "chenchunjian91@gmail.com", env_path=env_path)
    assert result.ok is True
    assert "SEC_EDGAR_CONTACT_EMAIL=chenchunjian91@gmail.com" in env_path.read_text(encoding="utf-8")
    assert sec_edgar_contact_email(provider) == "chenchunjian91@gmail.com"
    assert provider.headers["User-Agent"] == "UIAP/1.0 chenchunjian91@gmail.com"


def test_provider_configuration_save_updates_api_provider_without_returning_secret(tmp_path) -> None:
    provider = ProviderConfig(
        provider_id="firecrawl",
        name="Firecrawl",
        provider_type="crawl_api",
        auth_required=True,
        required_env_vars=["FIRECRAWL_API_KEY"],
    )
    env_path = tmp_path / ".env"
    result = save_provider_configuration(
        provider,
        ProviderConfigurationRequest(
            api_key="firecrawl-secret",
            base_url="https://api.firecrawl.dev/v1/scrape",
            auth_type="bearer",
            health_check_config={"endpoint": "https://api.firecrawl.dev/v1/scrape"},
            timeout_seconds=20,
        ),
        env_path=env_path,
    )
    assert result.ok is True
    assert result.status == "INSTALLED"
    assert "firecrawl-secret" not in result.model_dump_json()
    assert "FIRECRAWL_API_KEY=firecrawl-secret" in env_path.read_text(encoding="utf-8")
    assert provider.base_url == "https://api.firecrawl.dev/v1/scrape"
    assert provider.auth_type == "bearer"
    assert provider.health_check_config["endpoint"] == "https://api.firecrawl.dev/v1/scrape"
    assert provider.timeout_seconds == 20
    assert provider.lifecycle_state == "INSTALLED"


def test_provider_configuration_endpoint_updates_custom_api() -> None:
    provider_id = "test_configurable_custom_api"
    create = client.post(
        "/api/providers",
        json={
            "provider_id": provider_id,
            "name": "Test Configurable Custom API",
            "provider_type": "custom_api",
            "enabled": True,
            "priority": 99,
            "supported_task_types": ["custom_api_fetch"],
            "auth_type": "none",
            "method": "GET",
        },
    )
    assert create.status_code == 200
    try:
        response = client.post(
            f"/api/providers/{provider_id}/configuration",
            json={
                "base_url": "https://example.com/api",
                "method": "POST",
                "headers": {"X-Test": "true"},
                "query_params": {"limit": 5},
                "body_template": {"enabled": True},
                "health_check_config": {"endpoint": "https://example.com/health"},
                "retry_count": 2,
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["ok"] is True
        assert payload["status"] == "INSTALLED"
        saved = client.get(f"/api/providers/{provider_id}").json()
        assert saved["base_url"] == "https://example.com/api"
        assert saved["method"] == "POST"
        assert saved["headers"]["X-Test"] == "true"
        assert saved["query_params"]["limit"] == 5
        assert saved["body_template"]["enabled"] is True
        assert saved["health_check_config"]["endpoint"] == "https://example.com/health"
        assert saved["retry_count"] == 2
    finally:
        client.delete(f"/api/providers/{provider_id}")


def test_provider_install_requires_confirmation() -> None:
    response = client.post("/api/providers/scrapy/install", json={"confirm": False})
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is False
    assert payload["status"] == "CONFIRMATION_REQUIRED"


def test_product_task_submit_returns_setup_required_without_fake_data(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", tmp_path / "provider_state.json")
    monkeypatch.setattr("app.acquisition.lifecycle._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)

    class NoHttpClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            raise AssertionError("This test must not access real provider HTTP clients.")

        async def __aexit__(self, exc_type, exc, tb) -> None:
            return None

    monkeypatch.setattr("httpx.AsyncClient", NoHttpClient)

    originals = {
        raw["provider_id"]: registry.get_provider(raw["provider_id"]).model_copy(deep=True)
        for raw in registry.list_providers(masked=False)
        if "news_search" in raw.get("supported_task_types", [])
    }
    for original in originals.values():
        provider = original.model_copy(deep=True)
        if provider.auth_required:
            provider.required_env_vars = [f"MISSING_{provider.provider_id.upper()}_TEST_KEY"]
            provider.lifecycle_state = "API_KEY_REQUIRED"
            provider.health_status = "api_key_required"
            provider.api_key_configured = False
            provider.validation_message = "Missing test API key."
        else:
            provider.lifecycle_state = "CONFIGURATION_REQUIRED"
            provider.health_status = "configuration_required"
            provider.validation_message = "Test marks this provider as not executable."
        provider.installed = False
        provider.validation_expires_at = None
        registry.upsert_provider(provider)

    route_paths = {getattr(route, "path", "") for route in app.routes}
    assert "/api/tasks/submit" in route_paths

    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "collect_ai_news",
                "target": "AI agent infrastructure",
                "limit": 5,
                "output_formats": ["json", "html"],
            },
        )
        assert response.status_code != 404
        assert response.status_code == 200
        payload = response.json()
        assert payload["intent"] == "collect_ai_news"
        assert payload["decision_trace"]["selected_policy"] == "balanced"
        assert payload["decision_trace"]["candidate_sources"] == []
        assert any("not Product-ready" in warning for warning in payload["decision_trace"]["warnings"])
        assert payload["status"] == "setup_required"
        assert payload["result"]["items"] == []
        assert all(item.get("metadata", {}).get("fake_mode") is not True for item in payload["result"]["items"])
        assert "Provider:" in payload["message"]
        assert payload["result"]["execution_trace"]
        assert all(entry["status"] == "setup_required" for entry in payload["result"]["execution_trace"])
    finally:
        for provider in originals.values():
            registry.upsert_provider(provider)


def test_source_catalog_and_quota_apis(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", tmp_path / "provider_state.json")
    monkeypatch.setattr("app.acquisition.lifecycle._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)
    sources = client.get("/api/sources")
    assert sources.status_code == 200
    assert any(source["source_id"] == "newsapi" for source in sources.json())

    source = client.get("/api/sources/newsapi")
    assert source.status_code == 200
    assert source.json()["provider_lifecycle_state"] in {"API_KEY_REQUIRED", "READY", "HEALTH_CHECK_FAILED"}
    assert source.json()["reliability_level"] in {"A", "B", "C", "D"}
    assert "supported_intents" in source.json()

    quota = client.get("/api/quota/newsapi")
    assert quota.status_code == 200
    assert quota.json()["provider_id"] == "newsapi"


def test_browser_policy_requires_allowed_domains_when_enabled() -> None:
    response = client.put(
        "/api/browser/policies",
        json={
            "enabled": True,
            "mode": "manual_approve",
            "allowed_domains": [],
            "allow_login": False,
            "allow_click": True,
            "allow_download": True,
            "allow_form_submit": False,
        },
    )
    assert response.status_code == 400

    valid = client.put(
        "/api/browser/policies",
        json={
            "enabled": False,
            "mode": "manual_approve",
            "allowed_domains": [],
            "allow_login": False,
            "allow_click": True,
            "allow_download": True,
            "allow_form_submit": False,
        },
    )
    assert valid.status_code == 200


def test_storage_policy_and_cleanup() -> None:
    policy = client.get("/api/storage/policy")
    assert policy.status_code == 200
    assert policy.json()["retention"] in {"keep_1_day", "keep_7_days", "keep_30_days", "keep_forever_manual", "delete_after_download"}
    storage_root = Path(policy.json()["storage_root"]).resolve()
    assert storage_root == settings.storage_root
    assert storage_root.name == "storage"
    assert storage_root.parent.name == "universal-acquisition-agent"

    cleanup = client.post("/api/storage/cleanup")
    assert cleanup.status_code == 200
    assert "deleted" in cleanup.json()


def test_fake_acquire_items_include_source_reliability() -> None:
    response = client.post(
        "/api/developer/testing/fake-providers/acquire",
        json={"task_type": "web_search", "query": "AI reliability", "max_results": 1, "output_formats": ["json"]},
    )
    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["source_reliability"]["level"] in {"A", "B", "C", "D"}


def test_scrapy_diagnostics_missing_package(monkeypatch, tmp_path) -> None:
    def fake_run(command, **kwargs):
        assert command[-1] == "import scrapy; print(scrapy.__version__)"
        return SimpleNamespace(returncode=1, stdout="", stderr="ModuleNotFoundError: No module named 'scrapy'")

    monkeypatch.setattr("app.acquisition.tool_diagnostics.subprocess.run", fake_run)
    provider = ProviderConfig(provider_id="scrapy", name="Scrapy", provider_type="open_source_tool")
    result = diagnose_tool_provider(provider, project_root=tmp_path)
    assert result.status == "NOT_INSTALLED"
    assert result.package_installed is False
    assert result.package_name == "scrapy"
    assert result.import_error
    assert result.suggested_fix == "pip install scrapy"
    assert result.exit_code == 1


def test_scrapy_diagnostics_installed_but_runner_missing(monkeypatch, tmp_path) -> None:
    def fake_run(command, **kwargs):
        return SimpleNamespace(returncode=0, stdout="2.11.0\n", stderr="")

    monkeypatch.setattr("app.acquisition.tool_diagnostics.subprocess.run", fake_run)
    provider = ProviderConfig(provider_id="scrapy", name="Scrapy", provider_type="open_source_tool")
    result = diagnose_tool_provider(provider, project_root=tmp_path)
    assert result.status == "CONFIGURATION_REQUIRED"
    assert result.package_installed is True
    assert result.package_version == "2.11.0"
    assert result.runner_exists is False
    assert result.suggested_fix == "Create or configure scrapy_runner.py"


def test_scrapy_diagnostics_ready(monkeypatch, tmp_path) -> None:
    def fake_run(command, **kwargs):
        return SimpleNamespace(returncode=0, stdout="2.11.0\n", stderr="")

    monkeypatch.setattr("app.acquisition.tool_diagnostics.subprocess.run", fake_run)
    runner_path = tmp_path / "backend" / "app" / "acquisition" / "providers" / "crawl" / "scrapy_runner.py"
    runner_path.parent.mkdir(parents=True)
    runner_path.write_text("print('ready')\n", encoding="utf-8")
    provider = ProviderConfig(provider_id="scrapy", name="Scrapy", provider_type="open_source_tool")
    result = diagnose_tool_provider(provider, project_root=tmp_path)
    assert result.status == "READY"
    assert result.ok is True
    assert result.package_installed is True
    assert result.runner_exists is True


def test_crawl4ai_direct_mode_does_not_require_runner(monkeypatch, tmp_path) -> None:
    def fake_run(command, **kwargs):
        return SimpleNamespace(returncode=0, stdout="0.7.0\n", stderr="")

    monkeypatch.setattr("app.acquisition.tool_diagnostics.subprocess.run", fake_run)
    provider = ProviderConfig(provider_id="crawl4ai", name="Crawl4AI", provider_type="open_source_tool")
    result = diagnose_tool_provider(provider, project_root=tmp_path)
    assert result.ok is True
    assert result.status == "READY"
    assert result.package_installed is True
    assert result.runner_exists is False
    assert result.diagnostics["runner_required"] is False
    assert result.message == "Provider package is ready for direct connector execution."


def test_browser_use_direct_mode_does_not_require_runner(monkeypatch, tmp_path) -> None:
    def fake_run(command, **kwargs):
        return SimpleNamespace(returncode=0, stdout="0.1.0\n", stderr="")

    monkeypatch.setattr("app.acquisition.tool_diagnostics.subprocess.run", fake_run)
    provider = ProviderConfig(provider_id="browser_use", name="Browser Use", provider_type="browser")
    result = diagnose_tool_provider(provider, project_root=tmp_path)
    assert result.ok is True
    assert result.status == "READY"
    assert result.runner_exists is False
    assert result.diagnostics["runner_required"] is False


def test_decision_policy_crud_and_simulation() -> None:
    policies = client.get("/api/decision/policies")
    assert policies.status_code == 200
    assert any(policy["policy_id"] == "balanced" for policy in policies.json())

    payload = {
        "policy_id": "test_policy",
        "name": "Test Policy",
        "description": "Test custom decision policy.",
        "scope": {},
        "weights": {"intent_match": 50, "capability_match": 30, "provider_health": 20},
        "preferred_sources": ["tavily"],
        "excluded_sources": [],
        "min_reliability_level": "D",
        "max_cost_per_run": None,
        "max_latency_ms": None,
        "allow_paid_sources": True,
        "allow_browser_automation": False,
        "fallback_enabled": True,
        "enabled": True,
        "built_in": False,
        "default": False,
    }
    create = client.post("/api/decision/policies", json=payload)
    assert create.status_code == 200
    assert create.json()["policy_id"] == "test_policy"

    simulate = client.post(
        "/api/decision/simulate",
        json={"intent": "collect_ai_news", "decision_policy": "test_policy", "preferred_data_sources": ["tavily"]},
    )
    assert simulate.status_code == 200
    assert simulate.json()["selected_policy"] == "test_policy"
    assert any(candidate["provider_id"] == "tavily" for candidate in simulate.json()["candidate_sources"])

    delete = client.delete("/api/decision/policies/test_policy")
    assert delete.status_code == 200


def test_research_ai_company_simple_workflow_filters_incompatible_fallbacks() -> None:
    response = client.post(
        "/api/decision/simulate",
        json={
            "intent": "research_ai_company",
            "decision_policy": "deep_research",
            "preferred_data_sources": ["SEC EDGAR"],
        },
    )
    assert response.status_code == 200
    payload = response.json()
    candidate_ids = {candidate["provider_id"] for candidate in payload["candidate_sources"]}
    fallback_ids = set(payload["fallback_plan"])
    assert "sec_edgar" not in candidate_ids
    assert "alpha_vantage" not in candidate_ids
    assert "crawl4ai" not in candidate_ids
    assert "sec_edgar" not in fallback_ids
    assert "alpha_vantage" not in fallback_ids
    assert "crawl4ai" not in fallback_ids
    assert {"tavily", "serpapi", "custom_search"} & candidate_ids
    assert (
        "SEC EDGAR supports company_filings, not web_search. "
        "It was not used in this simple acquisition workflow."
    ) in payload["warnings"]


def test_registry_route_filters_fallback_candidates_by_task_type() -> None:
    providers = registry.route(
        "web_search",
        preferred=["sec_edgar", "alpha_vantage", "tavily"],
        excluded=[],
        fallback_enabled=True,
    )
    provider_ids = [provider.provider_id for provider in providers]
    assert "tavily" in provider_ids
    assert "serpapi" in provider_ids
    assert "sec_edgar" not in provider_ids
    assert "alpha_vantage" not in provider_ids
    assert all("web_search" in provider.supported_task_types for provider in providers)


def test_decision_engine_does_not_select_non_ready_provider(monkeypatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "valid-test-key")
    original_tavily = registry.get_provider("tavily").model_copy(deep=True)
    original_serpapi = registry.get_provider("serpapi").model_copy(deep=True)
    tavily = original_tavily.model_copy(deep=True)
    tavily.lifecycle_state = "READY"
    tavily.health_status = "ready"
    tavily.api_key_configured = True
    serpapi = original_serpapi.model_copy(deep=True)
    serpapi.lifecycle_state = "API_KEY_REQUIRED"
    serpapi.health_status = "api_key_required"
    serpapi.api_key_configured = False
    registry.upsert_provider(tavily)
    registry.upsert_provider(serpapi)
    try:
        response = client.post(
            "/api/decision/simulate",
            json={"intent": "research_topic", "target": "OpenAI", "preferred_data_sources": ["serpapi"]},
        )
        assert response.status_code == 200
        payload = response.json()
        selected_ids = [candidate["provider_id"] for candidate in payload["candidate_sources"] if candidate["selected"]]
        assert "serpapi" not in selected_ids
        assert selected_ids == ["tavily"]
        assert any("serpapi: not Product-ready" in warning for warning in payload["warnings"])
    finally:
        registry.upsert_provider(original_tavily)
        registry.upsert_provider(original_serpapi)


def test_user_added_provider_participates_in_decision_scoring() -> None:
    provider_id = "test_decision_provider"
    create = client.post(
        "/api/providers",
        json={
            "provider_id": provider_id,
            "name": "Test Decision Provider",
            "provider_type": "custom_api",
            "enabled": True,
            "priority": 5,
            "supported_task_types": ["news_search"],
            "supported_intents": ["collect_ai_news"],
            "supported_capabilities": ["acquire_news"],
            "reliability_level": "A",
            "cost_profile": {"cost_per_request": 0},
            "latency_profile": {"avg_ms": 500},
            "auth_required": False,
            "quota_config": {"daily_limit": 1000, "requests_used": 0},
            "health_check_config": {},
            "auth_type": "none",
            "base_url": "https://example.com/api",
            "method": "GET",
        },
    )
    assert create.status_code == 200
    provider = registry.get_provider(provider_id)
    provider.lifecycle_state = "READY"
    provider.health_status = "ready"
    provider.installed = True
    registry.upsert_provider(provider)
    response = client.post(
        "/api/decision/simulate",
        json={"intent": "collect_ai_news", "decision_policy": "balanced", "preferred_data_sources": [provider_id]},
    )
    assert response.status_code == 200
    candidates = response.json()["candidate_sources"]
    assert any(candidate["provider_id"] == provider_id for candidate in candidates)
    client.delete(f"/api/providers/{provider_id}")


def test_tavily_missing_key_returns_api_key_required(monkeypatch) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    provider = TavilyProvider(ProviderConfig(provider_id="tavily", name="Tavily", provider_type="search_api", auth_required=True))
    result = run_async(provider.test())
    assert result.ok is False
    assert result.status == "API_KEY_REQUIRED"
    assert result.api_key_configured is False
    assert result.suggested_fix == "Configure TAVILY_API_KEY in Provider settings or .env."


def test_crawl4ai_validate_mock_returns_ready(monkeypatch) -> None:
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module())
    provider = Crawl4AiProvider(ProviderConfig(provider_id="crawl4ai", name="Crawl4AI", provider_type="open_source_tool"))
    result = run_async(provider.validate())
    assert result.ok is True
    assert result.status == "READY"
    assert result.package_installed is True
    assert result.diagnostics["result_has_markdown"] is True
    assert result.diagnostics["result_title"] == "Example Domain"


def test_crawl4ai_validate_browser_missing_returns_runtime_required(monkeypatch) -> None:
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module(browser_missing=True))
    provider = Crawl4AiProvider(ProviderConfig(provider_id="crawl4ai", name="Crawl4AI", provider_type="open_source_tool"))
    result = run_async(provider.validate())
    assert result.ok is False
    assert result.status == "BROWSER_RUNTIME_REQUIRED"
    assert result.suggested_fix == "Install browser dependencies with `python -m playwright install chromium`."
    assert result.diagnostics["browser_runtime_missing"] is True


def test_crawl4ai_execute_mock_returns_webpage_item(monkeypatch) -> None:
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module())
    provider = Crawl4AiProvider(ProviderConfig(provider_id="crawl4ai", name="Crawl4AI", provider_type="open_source_tool"))
    item = run_async(provider.execute(ProviderRequestFactory.web_crawl_request()))[0]
    assert item.title == "Example Domain"
    assert item.original_url == "https://example.com"
    assert item.source_type == "webpage"
    assert "Example Domain" in item.markdown
    assert item.html
    assert item.structured_data["page_type"] == "generic_page"
    assert item.metadata["provider_id"] == "crawl4ai"
    assert item.metadata["page_type"] == "generic_page"
    assert item.metadata["extracted_article_count"] == 0


def test_crawl4ai_structures_google_news_mock(monkeypatch) -> None:
    html = """
    <html>
      <head><title>Google News</title><meta property="og:site_name" content="Google News"></head>
      <body>
        <main>
          <article>
            <a href="./articles/abc123">OpenAI launches a new enterprise AI system</a>
            <span>Reuters</span>
            <time datetime="2026-07-01T10:00:00Z">2 hours ago</time>
            <p>Microsoft customers will receive the feature first.</p>
            <img src="https://news.example.com/openai.jpg" alt="OpenAI">
          </article>
          <article>
            <a href="./articles/def456">AI chip startups raise new funding</a>
            <span>Bloomberg</span>
            <time datetime="2026-07-01T08:00:00Z">4 hours ago</time>
          </article>
        </main>
      </body>
    </html>
    """
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module(html=html, metadata={"title": "Google News"}))
    provider = Crawl4AiProvider(ProviderConfig(provider_id="crawl4ai", name="Crawl4AI", provider_type="open_source_tool"))
    request = ProviderRequestFactory.web_crawl_request(urls=["https://news.google.com/topstories?hl=en-US"])
    item = run_async(provider.execute(request))[0]
    structured = item.structured_data
    assert structured["page_type"] == "news_portal"
    assert len(structured["articles"]) == 2
    assert structured["articles"][0]["title"] == "OpenAI launches a new enterprise AI system"
    assert structured["articles"][0]["publisher"] == "Reuters"
    assert structured["articles"][0]["publish_time"] == "2026-07-01T10:00:00Z"
    assert structured["articles"][0]["image_url"] == "https://news.example.com/openai.jpg"


def test_crawl4ai_structures_github_readme_mock(monkeypatch) -> None:
    html = """
    <html>
      <head><title>README - example/project</title></head>
      <body>
        <article class="markdown-body entry-content">
          <h1>Project README</h1>
          <p>Install and usage documentation for the project.</p>
          <a href="#install">Install</a>
        </article>
      </body>
    </html>
    """
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module(html=html, metadata={"title": "README - example/project"}))
    provider = Crawl4AiProvider(ProviderConfig(provider_id="crawl4ai", name="Crawl4AI", provider_type="open_source_tool"))
    request = ProviderRequestFactory.web_crawl_request(urls=["https://github.com/example/project/blob/main/README.md"])
    item = run_async(provider.execute(request))[0]
    assert item.structured_data["page_type"] == "documentation"
    assert any(link["url"].endswith("#install") for link in item.structured_data["links"])


def test_crawl4ai_structures_article_from_jsonld_mock(monkeypatch) -> None:
    html = """
    <html>
      <head>
        <title>AI policy changes</title>
        <meta property="og:type" content="article">
        <script type="application/ld+json">
        {
          "@context": "https://schema.org",
          "@type": "NewsArticle",
          "headline": "AI policy changes reach enterprise teams",
          "url": "https://example.com/ai-policy",
          "datePublished": "2026-07-02T09:30:00Z",
          "description": "A short summary of the policy change.",
          "publisher": {"@type": "Organization", "name": "Example News"},
          "image": "https://example.com/policy.jpg"
        }
        </script>
      </head>
      <body><article><h1>AI policy changes reach enterprise teams</h1></article></body>
    </html>
    """
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module(html=html, metadata={"title": "AI policy changes"}))
    provider = Crawl4AiProvider(ProviderConfig(provider_id="crawl4ai", name="Crawl4AI", provider_type="open_source_tool"))
    request = ProviderRequestFactory.web_crawl_request(urls=["https://example.com/ai-policy"])
    item = run_async(provider.execute(request))[0]
    article = item.structured_data["articles"][0]
    assert item.structured_data["page_type"] == "article"
    assert article["title"] == "AI policy changes reach enterprise teams"
    assert article["publisher"] == "Example News"
    assert article["publish_time"] == "2026-07-02T09:30:00Z"


def test_crawl4ai_structures_documentation_mock(monkeypatch) -> None:
    html = """
    <html>
      <head><title>Getting started - Example Docs</title><meta name="description" content="Documentation guide"></head>
      <body>
        <nav aria-label="Documentation"></nav>
        <main><h1>Getting started</h1><p>Use this documentation to configure the API.</p></main>
      </body>
    </html>
    """
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module(html=html, metadata={"title": "Getting started - Example Docs"}))
    provider = Crawl4AiProvider(ProviderConfig(provider_id="crawl4ai", name="Crawl4AI", provider_type="open_source_tool"))
    request = ProviderRequestFactory.web_crawl_request(urls=["https://docs.example.com/guide/getting-started"])
    item = run_async(provider.execute(request))[0]
    assert item.structured_data["page_type"] == "documentation"
    assert item.structured_data["metadata"]["description"] == "Documentation guide"


def test_crawl_url_product_api_uses_crawl4ai_when_ready(monkeypatch) -> None:
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module())
    monkeypatch.setattr("app.acquisition.lifecycle.importlib.util.find_spec", lambda module_name: object() if module_name == "crawl4ai" else None)
    original = registry.get_provider("crawl4ai").model_copy(deep=True)
    original_firecrawl = registry.get_provider("firecrawl").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.installed = True
    ready.validation_message = "Provider validation completed successfully."
    firecrawl = original_firecrawl.model_copy(deep=True)
    firecrawl.lifecycle_state = "API_KEY_REQUIRED"
    firecrawl.health_status = "api_key_required"
    firecrawl.api_key_configured = False
    registry.upsert_provider(ready)
    registry.upsert_provider(firecrawl)
    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "crawl_url",
                "target": "https://example.com",
                "urls": ["https://example.com"],
                "preferred_data_sources": ["crawl4ai"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["result"]["provider_id"] == "crawl4ai"
        assert payload["result"]["items"][0]["source_type"] == "webpage"
        assert payload["result"]["items"][0]["original_url"] == "https://example.com"
        trace = next(entry for entry in payload["result"]["execution_trace"] if entry["provider_id"] == "crawl4ai" and entry["status"] == "completed")
        assert trace["diagnostics"]["page_type"] == "generic_page"
        assert trace["diagnostics"]["extracted_article_count"] == 0
    finally:
        registry.upsert_provider(original)
        registry.upsert_provider(original_firecrawl)


def test_product_api_skips_preferred_non_ready_provider_and_falls_back_to_ready(monkeypatch) -> None:
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module())
    monkeypatch.setattr("app.acquisition.lifecycle.importlib.util.find_spec", lambda module_name: object() if module_name == "crawl4ai" else None)
    original_scrapy = registry.get_provider("scrapy").model_copy(deep=True)
    original_crawl4ai = registry.get_provider("crawl4ai").model_copy(deep=True)
    original_firecrawl = registry.get_provider("firecrawl").model_copy(deep=True)
    scrapy = original_scrapy.model_copy(deep=True)
    scrapy.lifecycle_state = "CONFIGURATION_REQUIRED"
    scrapy.health_status = "configuration_required"
    crawl4ai = original_crawl4ai.model_copy(deep=True)
    crawl4ai.lifecycle_state = "READY"
    crawl4ai.health_status = "ready"
    crawl4ai.installed = True
    firecrawl = original_firecrawl.model_copy(deep=True)
    firecrawl.lifecycle_state = "API_KEY_REQUIRED"
    firecrawl.health_status = "api_key_required"
    firecrawl.api_key_configured = False
    registry.upsert_provider(scrapy)
    registry.upsert_provider(crawl4ai)
    registry.upsert_provider(firecrawl)
    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "crawl_url",
                "target": "https://example.com",
                "urls": ["https://example.com"],
                "preferred_data_sources": ["scrapy"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["result"]["provider_id"] == "crawl4ai"
        scrapy_trace = next(entry for entry in payload["result"]["execution_trace"] if entry["provider_id"] == "scrapy")
        assert scrapy_trace["status"] == "skipped"
        assert scrapy_trace["skipped_provider_id"] == "scrapy"
        assert "not READY" in scrapy_trace["skip_reason"]
    finally:
        registry.upsert_provider(original_scrapy)
        registry.upsert_provider(original_crawl4ai)
        registry.upsert_provider(original_firecrawl)


def test_product_api_excluded_ready_provider_is_not_executed(monkeypatch) -> None:
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module())
    monkeypatch.setattr("app.acquisition.lifecycle.importlib.util.find_spec", lambda module_name: object() if module_name == "crawl4ai" else None)
    monkeypatch.setenv("FIRECRAWL_API_KEY", "valid-firecrawl-key")
    monkeypatch.setattr("app.acquisition.providers.crawl.firecrawl_provider.httpx.AsyncClient", fake_firecrawl_client(200, firecrawl_success_payload()))
    original_firecrawl = registry.get_provider("firecrawl").model_copy(deep=True)
    original_crawl4ai = registry.get_provider("crawl4ai").model_copy(deep=True)
    firecrawl = original_firecrawl.model_copy(deep=True)
    firecrawl.lifecycle_state = "READY"
    firecrawl.health_status = "ready"
    firecrawl.api_key_configured = True
    firecrawl.installed = True
    crawl4ai = original_crawl4ai.model_copy(deep=True)
    crawl4ai.lifecycle_state = "READY"
    crawl4ai.health_status = "ready"
    crawl4ai.installed = True
    registry.upsert_provider(firecrawl)
    registry.upsert_provider(crawl4ai)
    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "crawl_url",
                "target": "https://example.com",
                "urls": ["https://example.com"],
                "preferred_data_sources": ["firecrawl"],
                "excluded_data_sources": ["firecrawl"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["result"]["provider_id"] == "crawl4ai"
        assert all(
            entry["provider_id"] != "firecrawl" or entry["status"] == "skipped"
            for entry in payload["result"]["execution_trace"]
        )
    finally:
        registry.upsert_provider(original_firecrawl)
        registry.upsert_provider(original_crawl4ai)


def test_firecrawl_missing_key_returns_api_key_required(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    provider = FirecrawlProvider(
        ProviderConfig(
            provider_id="firecrawl",
            name="Firecrawl",
            provider_type="crawl_api",
            auth_required=True,
            auth_type="bearer",
            base_url="https://api.firecrawl.dev/v1/scrape",
        )
    )
    result = run_async(provider.test())
    assert result.ok is False
    assert result.status == "API_KEY_REQUIRED"
    assert result.api_key_configured is False
    assert result.diagnostics["api_key_configured"] is False
    assert result.diagnostics["validation_endpoint"] == "https://api.firecrawl.dev/v1/scrape"


def test_firecrawl_invalid_key_mock_returns_authentication_failed(monkeypatch) -> None:
    monkeypatch.setenv("FIRECRAWL_API_KEY", "invalid-firecrawl-key")
    monkeypatch.setattr("app.acquisition.providers.crawl.firecrawl_provider.httpx.AsyncClient", fake_firecrawl_client(401, {"error": "unauthorized"}))
    provider = FirecrawlProvider(
        ProviderConfig(
            provider_id="firecrawl",
            name="Firecrawl",
            provider_type="crawl_api",
            auth_required=True,
            auth_type="bearer",
            base_url="https://api.firecrawl.dev/v1/scrape",
        )
    )
    result = run_async(provider.test())
    assert result.ok is False
    assert result.status == "AUTHENTICATION_FAILED"
    assert result.api_key_configured is True
    assert result.http_status == 401
    assert result.diagnostics["suggested_fix"] == "Check whether FIRECRAWL_API_KEY is valid."


def test_firecrawl_valid_mock_returns_ready(monkeypatch) -> None:
    monkeypatch.setenv("FIRECRAWL_API_KEY", "valid-firecrawl-key")
    monkeypatch.setattr("app.acquisition.providers.crawl.firecrawl_provider.httpx.AsyncClient", fake_firecrawl_client(200, firecrawl_success_payload()))
    provider = FirecrawlProvider(
        ProviderConfig(
            provider_id="firecrawl",
            name="Firecrawl",
            provider_type="crawl_api",
            auth_required=True,
            auth_type="bearer",
            base_url="https://api.firecrawl.dev/v1/scrape",
        )
    )
    result = run_async(provider.test())
    assert result.ok is True
    assert result.status == "READY"
    assert result.api_key_configured is True
    assert result.http_status == 200
    assert result.diagnostics["result_count"] == 1
    assert result.diagnostics["validation_url"] == "https://example.com"


def test_firecrawl_api_key_endpoint_then_test_returns_diagnostics(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", tmp_path / "provider_state.json")
    monkeypatch.setattr("app.acquisition.lifecycle._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    monkeypatch.setattr("app.acquisition.providers.crawl.firecrawl_provider.httpx.AsyncClient", fake_firecrawl_client(200, firecrawl_success_payload()))
    original = registry.get_provider("firecrawl").model_copy(deep=True)
    config = original.model_copy(deep=True)
    config.lifecycle_state = "API_KEY_REQUIRED"
    config.health_status = "api_key_required"
    config.api_key_configured = False
    registry.upsert_provider(config)
    try:
        save_response = client.post("/api/providers/firecrawl/api-key", json={"api_key": "valid-firecrawl-key"})
        assert save_response.status_code == 200
        assert save_response.json()["ok"] is True
        test_response = client.post("/api/providers/firecrawl/test")
        assert test_response.status_code == 200
        payload = test_response.json()
        assert payload["status"] == "READY"
        assert payload["api_key_configured"] is True
        assert payload["diagnostics"]["api_key_configured"] is True
        assert payload["diagnostics"]["http_status"] == 200
        assert payload["diagnostics"]["response_excerpt"]
    finally:
        registry.upsert_provider(original)


def test_firecrawl_execute_crawl_url_mock_returns_webpage_item(monkeypatch) -> None:
    monkeypatch.setenv("FIRECRAWL_API_KEY", "valid-firecrawl-key")
    monkeypatch.setattr("app.acquisition.providers.crawl.firecrawl_provider.httpx.AsyncClient", fake_firecrawl_client(200, firecrawl_success_payload()))
    provider = FirecrawlProvider(
        ProviderConfig(
            provider_id="firecrawl",
            name="Firecrawl",
            provider_type="crawl_api",
            auth_required=True,
            auth_type="bearer",
            base_url="https://api.firecrawl.dev/v1/scrape",
        )
    )
    items = run_async(provider.execute(ProviderRequestFactory.web_crawl_request()))
    assert len(items) == 1
    item = items[0]
    assert item.title == "Example Domain"
    assert item.original_url == "https://example.com"
    assert item.source_type == "webpage"
    assert item.content
    assert item.citation["provider"] == "firecrawl"
    assert item.metadata["scoped_capability"] == "single_url_scrape"


def test_product_task_crawl_url_uses_firecrawl_when_preferred_and_ready(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", tmp_path / "provider_state.json")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "valid-firecrawl-key")
    monkeypatch.setattr("app.acquisition.providers.crawl.firecrawl_provider.httpx.AsyncClient", fake_firecrawl_client(200, firecrawl_success_payload()))
    original = registry.get_provider("firecrawl").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.api_key_configured = True
    ready.installed = True
    ready.auth_type = "bearer"
    ready.base_url = "https://api.firecrawl.dev/v1/scrape"
    ready.validation_message = "Provider validation completed successfully."
    registry.upsert_provider(ready)
    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "crawl_url",
                "target": "https://example.com",
                "urls": ["https://example.com"],
                "preferred_data_sources": ["firecrawl"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["result"]["provider_id"] == "firecrawl"
        assert payload["result"]["items"][0]["source_type"] == "webpage"
        trace = payload["result"]["execution_trace"][-1]
        assert trace["provider_id"] == "firecrawl"
        assert trace["provider_lifecycle_state"] == "READY"
        assert trace["diagnostics"]["provider_lifecycle_state"] == "READY"
        assert trace["diagnostics"]["api_key_configured"] is True
        assert trace["diagnostics"]["http_status"] == 200
        assert trace["diagnostics"]["response_excerpt"]
    finally:
        registry.upsert_provider(original)


def test_browser_use_validate_reports_llm_configuration(monkeypatch) -> None:
    monkeypatch.setitem(__import__("sys").modules, "browser_use", fake_browser_use_module())
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("AZURE_OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    provider = BrowserUseProvider(ProviderConfig(provider_id="browser_use", name="Browser Use", provider_type="browser"))
    result = run_async(provider.validate())
    assert result.ok is False
    assert result.status == "CONFIGURATION_REQUIRED"
    assert result.diagnostics["runner_required"] is False
    assert result.diagnostics["llm_configured"] is False


def test_readiness_gate_blocks_browser_use_even_if_ready(monkeypatch) -> None:
    monkeypatch.setitem(__import__("sys").modules, "browser_use", fake_browser_use_module())
    monkeypatch.setattr("app.acquisition.lifecycle.importlib.util.find_spec", lambda module_name: object() if module_name == "browser_use" else None)
    monkeypatch.setenv("OPENAI_API_KEY", "valid-openai-key")
    original = registry.get_provider("browser_use").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.installed = True
    registry.upsert_provider(ready)
    try:
        response = client.post(
            "/api/acquire",
            json={
                "task_type": "browser_task",
                "query": "https://example.com",
                "urls": ["https://example.com"],
                "preferred_providers": ["browser_use"],
                "fallback_enabled": False,
                "max_results": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "setup_required"
        trace = payload["execution_trace"][0]
        assert trace["provider_id"] == "browser_use"
        assert trace["skipped_provider_id"] == "browser_use"
        assert trace["diagnostics"]["product_ready"] is False
        assert "not enabled in Product API" in trace["diagnostics"]["readiness_reason"]
    finally:
        registry.upsert_provider(original)


def test_shell_media_provider_does_not_return_fake_product_data() -> None:
    original = registry.get_provider("youtube").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.installed = True
    ready.base_url = "https://example.com/youtube"
    registry.upsert_provider(ready)
    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "collect_media",
                "target": "OpenAI",
                "preferred_data_sources": ["youtube"],
                "advanced_overrides": {"fallback_enabled": False},
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "setup_required"
        assert payload["result"]["items"] == []
        assert "fake" not in payload["message"].lower()
        trace = payload["result"]["execution_trace"][0]
        assert trace["provider_id"] == "youtube"
        assert trace["diagnostics"]["product_ready"] is False
        assert "no real execute" in trace["diagnostics"]["readiness_reason"]
    finally:
        registry.upsert_provider(original)


def test_playwright_validate_browser_missing_returns_runtime_required(monkeypatch) -> None:
    install_fake_playwright(monkeypatch, browser_missing=True)
    from app.acquisition.providers.browser.playwright_provider import PlaywrightProvider

    provider = PlaywrightProvider(ProviderConfig(provider_id="playwright", name="Playwright", provider_type="browser"))
    result = run_async(provider.validate())
    assert result.ok is False
    assert result.status == "BROWSER_RUNTIME_REQUIRED"
    assert result.suggested_fix == "Install browser dependencies with `python -m playwright install chromium`."
    assert result.diagnostics["browser_runtime_missing"] is True


def test_playwright_execute_mock_returns_browser_item(monkeypatch) -> None:
    install_fake_playwright(monkeypatch)
    from app.acquisition.providers.browser.playwright_provider import PlaywrightProvider

    provider = PlaywrightProvider(ProviderConfig(provider_id="playwright", name="Playwright", provider_type="browser"))
    items = run_async(provider.execute(ProviderRequestFactory.browser_task_request()))
    assert len(items) == 1
    item = items[0]
    assert item.title == "Example Domain"
    assert item.original_url == "https://example.com"
    assert item.url == "https://example.com/final"
    assert item.source_type == "browser"
    assert item.html
    assert item.screenshot_path


def test_ready_provider_state_persists_after_registry_reload(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    provider_id = "state_persist_provider"
    provider = ProviderConfig(
        provider_id=provider_id,
        name="State Persist Provider",
        provider_type="custom_api",
        supported_task_types=["custom_api_fetch"],
        base_url="https://example.com/api",
    )
    original_exists = True
    try:
        try:
            original = registry.get_provider(provider_id).model_copy(deep=True)
        except KeyError:
            original_exists = False
            original = None
        registry.upsert_provider(provider)
        stored = registry.get_provider(provider_id)
        state_path.write_text(
            __import__("json").dumps(
                {
                    provider_id: {
                        "provider_id": provider_id,
                        "lifecycle_state": "READY",
                        "health_status": "ready",
                        "last_success": "2026-06-30T00:00:00+00:00",
                        "last_failure": None,
                        "latency_ms": 123,
                        "diagnostics": {"ok": True},
                        "validation_expires_at": validation_expiry(),
                        "config_hash": config_hash(stored),
                        "last_error": None,
                        "validation_message": "Provider validation completed successfully.",
                    }
                }
            ),
            encoding="utf-8",
        )
        reloaded = ProviderRegistry()
        loaded = reloaded.get_provider(provider_id)
        assert loaded.lifecycle_state == "READY"
        assert loaded.health_status == "ready"
        assert loaded.validation_expires_at
        assert loaded.diagnostics == {"ok": True}
    finally:
        if original_exists and original is not None:
            registry.upsert_provider(original)
        else:
            try:
                registry.delete_provider(provider_id)
            except KeyError:
                pass


def test_tavily_ready_state_persists_after_registry_reload(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    monkeypatch.setenv("TAVILY_API_KEY", "valid-tavily-key")
    original = registry.get_provider("tavily").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.api_key_configured = True
    ready.installed = True
    ready.validation_message = "Provider validation completed successfully."
    ready.diagnostics = {"validation_query": "OpenAI", "http_status": 200}
    registry.upsert_provider(ready)
    try:
        stored = registry.get_provider("tavily")
        state_path.write_text(
            __import__("json").dumps(
                {
                    "tavily": {
                        "provider_id": "tavily",
                        "lifecycle_state": "READY",
                        "health_status": "ready",
                        "last_success": "2026-07-01T00:00:00+00:00",
                        "last_failure": None,
                        "latency_ms": 123,
                        "diagnostics": stored.diagnostics,
                        "validation_expires_at": validation_expiry(),
                        "config_hash": config_hash(stored),
                        "last_error": None,
                        "validation_message": "Provider validation completed successfully.",
                    }
                }
            ),
            encoding="utf-8",
        )
        reloaded = ProviderRegistry()
        loaded = reloaded.get_provider("tavily")
        assert loaded.lifecycle_state == "READY"
        assert loaded.health_status == "ready"
        assert loaded.validation_message == "Provider validation completed successfully."
        assert loaded.diagnostics["validation_query"] == "OpenAI"
    finally:
        registry.upsert_provider(original)


def test_expired_ready_provider_remains_ready_after_reload(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    provider = ProviderConfig(
        provider_id="expired_state_provider",
        name="Expired State Provider",
        provider_type="custom_api",
        supported_task_types=["custom_api_fetch"],
        base_url="https://example.com/api",
    )
    state_path.write_text(
        __import__("json").dumps(
            {
                provider.provider_id: {
                    "provider_id": provider.provider_id,
                    "lifecycle_state": "READY",
                    "health_status": "ready",
                    "last_success": "2026-06-28T00:00:00+00:00",
                    "last_failure": None,
                    "latency_ms": 10,
                    "diagnostics": {},
                    "validation_expires_at": "2026-06-29T00:00:00+00:00",
                    "config_hash": config_hash(provider),
                    "last_error": None,
                    "validation_message": "Provider validation completed successfully.",
                }
            }
        ),
        encoding="utf-8",
    )
    registry.upsert_provider(provider)
    try:
        refreshed = registry.get_provider(provider.provider_id)
        assert refreshed.lifecycle_state == "READY"
        assert refreshed.health_status == "ready"
        assert refreshed.validation_message == "Provider validation completed successfully."
    finally:
        registry.delete_provider(provider.provider_id)


def test_config_hash_change_invalidates_ready_state(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    provider = ProviderConfig(
        provider_id="hash_state_provider",
        name="Hash State Provider",
        provider_type="custom_api",
        supported_task_types=["custom_api_fetch"],
        base_url="https://example.com/api",
    )
    changed = provider.model_copy(deep=True)
    changed.base_url = "https://example.com/changed"
    state_path.write_text(
        __import__("json").dumps(
            {
                provider.provider_id: {
                    "provider_id": provider.provider_id,
                    "lifecycle_state": "READY",
                    "health_status": "ready",
                    "last_success": "2026-06-30T00:00:00+00:00",
                    "diagnostics": {},
                    "validation_expires_at": validation_expiry(),
                    "config_hash": config_hash(provider),
                }
            }
        ),
        encoding="utf-8",
    )
    registry.upsert_provider(changed)
    try:
        refreshed = registry.get_provider(provider.provider_id)
        assert refreshed.lifecycle_state == "INSTALLED"
        assert refreshed.health_status == "installed"
    finally:
        registry.delete_provider(provider.provider_id)


def test_compatible_ready_state_restores_when_secret_hash_changes(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    provider = ProviderConfig(
        provider_id="compatible_ready_provider",
        name="Compatible Ready Provider",
        provider_type="data_api",
        supported_task_types=["custom_api_fetch"],
        base_url="https://example.com/api",
        auth_required=True,
        required_env_vars=["COMPATIBLE_READY_API_KEY"],
        lifecycle_state="INSTALLED",
        health_status="installed",
        installed=True,
        api_key_configured=True,
    )
    monkeypatch.setenv("COMPATIBLE_READY_API_KEY", "current-secret")
    state_path.write_text(
        __import__("json").dumps(
            {
                provider.provider_id: {
                    "provider_id": provider.provider_id,
                    "lifecycle_state": "READY",
                    "health_status": "ready",
                    "last_success": "2026-07-01T00:00:00+00:00",
                    "diagnostics": {
                        "base_url": "https://example.com/api",
                        "validation_endpoint": "https://example.com/api",
                        "http_status": 200,
                    },
                    "validation_expires_at": "2026-07-02T00:00:00+00:00",
                    "config_hash": "old-secret-fingerprint-hash",
                    "validation_message": "Provider validation completed successfully.",
                }
            }
        ),
        encoding="utf-8",
    )
    registry.upsert_provider(provider)
    try:
        refreshed = registry.get_provider(provider.provider_id)
        assert refreshed.lifecycle_state == "READY"
        assert refreshed.health_status == "ready"
        assert refreshed.validation_message == "Provider validation completed successfully."
        state = __import__("json").loads(state_path.read_text(encoding="utf-8"))
        assert state[provider.provider_id]["config_hash"] == refreshed.config_hash
    finally:
        registry.delete_provider(provider.provider_id)


def test_ready_snapshot_migrates_stale_provider_state_hash(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    provider = ProviderConfig(
        provider_id="snapshot_state_provider",
        name="Snapshot State Provider",
        provider_type="custom_api",
        supported_task_types=["custom_api_fetch"],
        base_url="https://example.com/api",
    )
    provider.lifecycle_state = "READY"
    provider.health_status = "ready"
    provider.last_success = "2026-06-30T00:00:00+00:00"
    provider.validation_expires_at = validation_expiry()
    provider.config_hash = config_hash(provider)
    provider.diagnostics = {"snapshot": "ok"}
    state_path.write_text(
        __import__("json").dumps(
            {
                provider.provider_id: {
                    "provider_id": provider.provider_id,
                    "lifecycle_state": "READY",
                    "health_status": "ready",
                    "last_success": provider.last_success,
                    "diagnostics": {"old": "hash"},
                    "validation_expires_at": provider.validation_expires_at,
                    "config_hash": "stale-hash",
                }
            }
        ),
        encoding="utf-8",
    )
    registry.upsert_provider(provider)
    try:
        refreshed = registry.get_provider(provider.provider_id)
        assert refreshed.lifecycle_state == "READY"
        assert refreshed.health_status == "ready"
        assert refreshed.diagnostics == {"snapshot": "ok"}
        state = __import__("json").loads(state_path.read_text(encoding="utf-8"))
        assert state[provider.provider_id]["config_hash"] == refreshed.config_hash
    finally:
        registry.delete_provider(provider.provider_id)


def test_expired_ready_snapshot_migrates_stale_provider_state_hash(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    provider = ProviderConfig(
        provider_id="expired_snapshot_state_provider",
        name="Expired Snapshot State Provider",
        provider_type="custom_api",
        supported_task_types=["custom_api_fetch"],
        base_url="https://example.com/api",
    )
    provider.lifecycle_state = "READY"
    provider.health_status = "ready"
    provider.last_success = "2026-06-30T00:00:00+00:00"
    provider.validation_expires_at = "2026-06-29T00:00:00+00:00"
    provider.config_hash = "old-provider-snapshot-hash"
    provider.diagnostics = {"snapshot": "expired_but_ready"}
    state_path.write_text(
        __import__("json").dumps(
            {
                provider.provider_id: {
                    "provider_id": provider.provider_id,
                    "lifecycle_state": "READY",
                    "health_status": "ready",
                    "last_success": provider.last_success,
                    "diagnostics": {"old": "hash"},
                    "validation_expires_at": provider.validation_expires_at,
                    "config_hash": "stale-hash",
                }
            }
        ),
        encoding="utf-8",
    )
    registry.upsert_provider(provider)
    try:
        refreshed = registry.get_provider(provider.provider_id)
        assert refreshed.lifecycle_state == "READY"
        assert refreshed.health_status == "ready"
        assert refreshed.diagnostics == {"snapshot": "expired_but_ready"}
        state = __import__("json").loads(state_path.read_text(encoding="utf-8"))
        assert state[provider.provider_id]["config_hash"] == refreshed.config_hash
    finally:
        registry.delete_provider(provider.provider_id)


def test_provider_state_loader_accepts_utf8_bom(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    provider = ProviderConfig(
        provider_id="bom_state_provider",
        name="BOM State Provider",
        provider_type="custom_api",
        supported_task_types=["custom_api_fetch"],
        base_url="https://example.com/api",
    )
    state_path.write_text(
        __import__("json").dumps(
            {
                provider.provider_id: {
                    "provider_id": provider.provider_id,
                    "lifecycle_state": "READY",
                    "health_status": "ready",
                    "last_success": "2026-06-30T00:00:00+00:00",
                    "diagnostics": {"encoding": "utf-8-sig"},
                    "validation_expires_at": validation_expiry(),
                    "config_hash": config_hash(provider),
                }
            }
        ),
        encoding="utf-8-sig",
    )
    registry.upsert_provider(provider)
    try:
        refreshed = registry.get_provider(provider.provider_id)
        assert refreshed.lifecycle_state == "READY"
        assert refreshed.health_status == "ready"
        assert refreshed.diagnostics == {"encoding": "utf-8-sig"}
    finally:
        registry.delete_provider(provider.provider_id)


def test_product_api_auto_validates_expired_provider(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    monkeypatch.setitem(__import__("sys").modules, "crawl4ai", fake_crawl4ai_module())
    monkeypatch.setattr("app.acquisition.lifecycle.importlib.util.find_spec", lambda module_name: object() if module_name == "crawl4ai" else None)
    original = registry.get_provider("crawl4ai").model_copy(deep=True)
    base = original.model_copy(deep=True)
    base.lifecycle_state = "INSTALLED"
    base.health_status = "installed"
    registry.upsert_provider(base)
    expired = registry.get_provider("crawl4ai")
    state_path.write_text(
        __import__("json").dumps(
            {
                "crawl4ai": {
                    "provider_id": "crawl4ai",
                    "lifecycle_state": "READY",
                    "health_status": "ready",
                    "last_success": "2026-06-28T00:00:00+00:00",
                    "last_failure": None,
                    "latency_ms": 10,
                    "diagnostics": {},
                    "validation_expires_at": "2026-06-29T00:00:00+00:00",
                    "config_hash": config_hash(expired),
                    "last_error": None,
                    "validation_message": "Provider validation completed successfully.",
                }
            }
        ),
        encoding="utf-8",
    )
    try:
        response = client.post(
            "/api/acquire",
            json={
                "task_type": "web_crawl",
                "query": "https://example.com",
                "urls": ["https://example.com"],
                "preferred_providers": ["crawl4ai"],
                "fallback_enabled": False,
                "max_results": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["provider_id"] == "crawl4ai"
        assert registry.get_provider("crawl4ai").lifecycle_state == "READY"
    finally:
        registry.upsert_provider(original)


def test_newsapi_ready_state_persists_after_registry_reload(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    env_path = tmp_path / ".env"
    env_path.write_text("NEWSAPI_API_KEY=valid-news-key\n", encoding="utf-8")
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    monkeypatch.setattr("app.acquisition.lifecycle._default_env_path", lambda: env_path)
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: env_path)
    monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)
    monkeypatch.setattr(
        "app.acquisition.providers.data_api.newsapi_provider.httpx.AsyncClient",
        fake_get_client(
            {
                "status": "ok",
                "totalResults": 1,
                "articles": [
                    {
                        "source": {"id": "example", "name": "Example News"},
                        "title": "OpenAI headline",
                        "url": "https://example.com/openai",
                        "publishedAt": "2026-06-30T00:00:00Z",
                        "content": "OpenAI content",
                    }
                ],
            }
        ),
    )
    original = registry.get_provider("newsapi").model_copy(deep=True)
    config = original.model_copy(deep=True)
    config.lifecycle_state = "INSTALLED"
    config.health_status = "installed"
    registry.upsert_provider(config)
    try:
        refreshed = registry.get_provider("newsapi")
        result = run_async(validate_provider(NewsApiProvider(refreshed), refreshed))
        registry.upsert_provider(refreshed)
        assert result.ok is True
        assert state_path.exists()
        reloaded = ProviderRegistry()
        loaded = reloaded.get_provider("newsapi")
        assert loaded.lifecycle_state == "READY"
        assert loaded.health_status == "ready"
        assert loaded.last_success
        assert loaded.latency_ms is not None
        assert loaded.diagnostics["validation_query"] == "OpenAI"
    finally:
        registry.upsert_provider(original)


def test_alpha_vantage_ready_state_persists_after_registry_reload(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    env_path = tmp_path / ".env"
    env_path.write_text("ALPHA_VANTAGE_API_KEY=valid-alpha-key\n", encoding="utf-8")
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    monkeypatch.setattr("app.acquisition.lifecycle._default_env_path", lambda: env_path)
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: env_path)
    monkeypatch.delenv("ALPHA_VANTAGE_API_KEY", raising=False)
    monkeypatch.delenv("ALPHAVANTAGE_API_KEY", raising=False)
    monkeypatch.setattr(
        "app.acquisition.providers.data_api.alphavantage_provider.httpx.AsyncClient",
        fake_get_client({"Global Quote": {"01. symbol": "IBM", "05. price": "100.00", "07. latest trading day": "2026-06-30"}}),
    )
    original = registry.get_provider("alpha_vantage").model_copy(deep=True)
    config = original.model_copy(deep=True)
    config.lifecycle_state = "INSTALLED"
    config.health_status = "installed"
    registry.upsert_provider(config)
    try:
        refreshed = registry.get_provider("alpha_vantage")
        result = run_async(validate_provider(AlphaVantageProvider(refreshed), refreshed))
        registry.upsert_provider(refreshed)
        assert result.ok is True
        assert state_path.exists()
        reloaded = ProviderRegistry()
        loaded = reloaded.get_provider("alpha_vantage")
        assert loaded.lifecycle_state == "READY"
        assert loaded.health_status == "ready"
        assert loaded.last_success
        assert loaded.latency_ms is not None
        assert loaded.diagnostics["validation_symbol"] == "IBM"
    finally:
        registry.upsert_provider(original)


def test_newsapi_timeout_validation_preserves_valid_ready_state(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    env_path = tmp_path / ".env"
    env_path.write_text("NEWSAPI_API_KEY=valid-news-key\n", encoding="utf-8")
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    monkeypatch.setattr("app.acquisition.lifecycle._default_env_path", lambda: env_path)
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: env_path)
    monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)
    original = registry.get_provider("newsapi").model_copy(deep=True)
    config = original.model_copy(deep=True)
    config.lifecycle_state = "INSTALLED"
    config.health_status = "installed"
    registry.upsert_provider(config)
    ready = registry.get_provider("newsapi")
    state_path.write_text(
        __import__("json").dumps(
            {
                "newsapi": {
                    "provider_id": "newsapi",
                    "lifecycle_state": "READY",
                    "health_status": "ready",
                    "last_success": "2026-06-30T00:00:00+00:00",
                    "last_failure": None,
                    "latency_ms": 50,
                    "diagnostics": {"previous": "ok"},
                    "validation_expires_at": validation_expiry(),
                    "config_hash": config_hash(ready),
                    "last_error": None,
                    "validation_message": "Provider validation completed successfully.",
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("app.acquisition.providers.data_api.newsapi_provider.httpx.AsyncClient", fake_timeout_client("news timeout"))
    try:
        refreshed = registry.get_provider("newsapi")
        result = run_async(validate_provider(NewsApiProvider(refreshed), refreshed))
        registry.upsert_provider(refreshed)
        assert result.ok is False
        assert result.status == "HEALTH_CHECK_FAILED"
        loaded = ProviderRegistry().get_provider("newsapi")
        assert loaded.lifecycle_state == "READY"
        assert loaded.health_status == "ready"
        assert loaded.last_success == "2026-06-30T00:00:00+00:00"
        assert loaded.last_failure
        assert loaded.diagnostics["ready_state_preserved"] is True
    finally:
        registry.upsert_provider(original)


def test_alpha_vantage_timeout_validation_preserves_valid_ready_state(monkeypatch, tmp_path) -> None:
    state_path = tmp_path / "provider_state.json"
    env_path = tmp_path / ".env"
    env_path.write_text("ALPHA_VANTAGE_API_KEY=valid-alpha-key\n", encoding="utf-8")
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", state_path)
    monkeypatch.setattr("app.acquisition.lifecycle._default_env_path", lambda: env_path)
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: env_path)
    monkeypatch.delenv("ALPHA_VANTAGE_API_KEY", raising=False)
    monkeypatch.delenv("ALPHAVANTAGE_API_KEY", raising=False)
    original = registry.get_provider("alpha_vantage").model_copy(deep=True)
    config = original.model_copy(deep=True)
    config.lifecycle_state = "INSTALLED"
    config.health_status = "installed"
    registry.upsert_provider(config)
    ready = registry.get_provider("alpha_vantage")
    state_path.write_text(
        __import__("json").dumps(
            {
                "alpha_vantage": {
                    "provider_id": "alpha_vantage",
                    "lifecycle_state": "READY",
                    "health_status": "ready",
                    "last_success": "2026-06-30T00:00:00+00:00",
                    "last_failure": None,
                    "latency_ms": 50,
                    "diagnostics": {"previous": "ok"},
                    "validation_expires_at": validation_expiry(),
                    "config_hash": config_hash(ready),
                    "last_error": None,
                    "validation_message": "Provider validation completed successfully.",
                }
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr("app.acquisition.providers.data_api.alphavantage_provider.httpx.AsyncClient", fake_timeout_client("alpha timeout"))
    try:
        refreshed = registry.get_provider("alpha_vantage")
        result = run_async(validate_provider(AlphaVantageProvider(refreshed), refreshed))
        registry.upsert_provider(refreshed)
        assert result.ok is False
        assert result.status == "HEALTH_CHECK_FAILED"
        loaded = ProviderRegistry().get_provider("alpha_vantage")
        assert loaded.lifecycle_state == "READY"
        assert loaded.health_status == "ready"
        assert loaded.last_success == "2026-06-30T00:00:00+00:00"
        assert loaded.last_failure
        assert loaded.diagnostics["ready_state_preserved"] is True
    finally:
        registry.upsert_provider(original)


def test_tavily_invalid_key_mock_returns_authentication_failed(monkeypatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "invalid-test-key")
    monkeypatch.setattr("app.acquisition.providers.search.tavily_provider.httpx.AsyncClient", fake_tavily_client(401, {"error": "unauthorized"}))
    provider = TavilyProvider(ProviderConfig(provider_id="tavily", name="Tavily", provider_type="search_api", auth_required=True))
    result = run_async(provider.test())
    assert result.ok is False
    assert result.status == "AUTHENTICATION_FAILED"
    assert result.http_status == 401
    assert result.suggested_fix == "Check whether TAVILY_API_KEY is valid."


def test_tavily_valid_mock_returns_ready(monkeypatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "valid-test-key")
    monkeypatch.setattr("app.acquisition.providers.search.tavily_provider.httpx.AsyncClient", fake_tavily_client(200, {"results": [{"title": "OpenAI"}]}))
    provider = TavilyProvider(ProviderConfig(provider_id="tavily", name="Tavily", provider_type="search_api", auth_required=True))
    result = run_async(provider.test())
    assert result.ok is True
    assert result.status == "READY"
    assert result.http_status == 200
    assert result.diagnostics["result_count"] == 1
    assert result.diagnostics["validation_query"] == "OpenAI"


def test_tavily_test_endpoint_updates_lifecycle_on_success(monkeypatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "valid-test-key")
    monkeypatch.setattr("app.acquisition.providers.search.tavily_provider.httpx.AsyncClient", fake_tavily_client(200, {"results": [{"title": "OpenAI"}]}))
    original = registry.get_provider("tavily").model_copy(deep=True)
    try:
        response = client.post("/api/providers/tavily/test")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "READY"
        updated = registry.get_provider("tavily")
        assert updated.lifecycle_state == "READY"
        assert updated.health_status == "ready"
        assert updated.last_success
        assert updated.last_error is None
    finally:
        registry.upsert_provider(original)


def test_tavily_execute_empty_exception_returns_non_empty_diagnostics(monkeypatch) -> None:
    async def raise_empty_exception(self, request):
        raise Exception()

    monkeypatch.setenv("TAVILY_API_KEY", "valid-test-key")
    monkeypatch.setattr(TavilyProvider, "execute", raise_empty_exception)
    original = registry.get_provider("tavily").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.api_key_configured = True
    ready.installed = True
    registry.upsert_provider(ready)
    try:
        response = client.post(
            "/api/acquire",
            json={
                "task_type": "web_search",
                "query": "OpenAI",
                "preferred_providers": ["tavily"],
                "fallback_enabled": False,
                "max_results": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "error_unknown"
        assert payload["errors"][0] == "tavily: Exception()"
        trace = payload["execution_trace"][0]
        assert trace["provider_id"] == "tavily"
        assert trace["status"] == "failed"
        assert trace["error"] == "tavily: Exception()"
        assert trace["diagnostics"]["exception_type"] == "Exception"
        assert trace["diagnostics"]["exception_repr"] == "Exception()"
        assert trace["diagnostics"]["exception_message"] == "Exception()"
        assert trace["diagnostics"]["provider_id"] == "tavily"
        assert trace["diagnostics"]["task_type"] == "web_search"
        assert trace["diagnostics"]["request_summary"]["max_results"] == 1
    finally:
        registry.upsert_provider(original)


def test_tavily_execute_http_error_includes_request_diagnostics(monkeypatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "valid-test-key")
    monkeypatch.setattr(
        "app.acquisition.providers.search.tavily_provider.httpx.AsyncClient",
        fake_tavily_client(500, {"error": "upstream failed"}),
    )
    provider = TavilyProvider(
        ProviderConfig(
            provider_id="tavily",
            name="Tavily",
            provider_type="search_api",
            auth_required=True,
            base_url="https://api.tavily.com/search",
        )
    )
    try:
        run_async(provider.execute(ProviderRequestFactory.web_search_request()))
        assert False, "Expected Tavily execution to fail."
    except Exception as exc:
        assert str(exc)
        diagnostics = exc.diagnostics
        assert diagnostics["http_status"] == 500
        assert "upstream failed" in diagnostics["response_excerpt"]
        assert diagnostics["request_url"] == "https://api.tavily.com/search"
        assert diagnostics["query"] == "OpenAI"
        assert diagnostics["max_results"] == 1
        assert diagnostics["search_depth"] == "basic"
        assert diagnostics["suggested_fix"] == "Check Tavily request parameters and service availability."


def test_newsapi_missing_key_returns_api_key_required(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("NEWSAPI_API_KEY", raising=False)
    provider = NewsApiProvider(ProviderConfig(provider_id="newsapi", name="NewsAPI", provider_type="data_api", auth_required=True))
    result = run_async(provider.test())
    assert result.ok is False
    assert result.status == "API_KEY_REQUIRED"
    assert result.suggested_fix == "Configure NEWSAPI_API_KEY."


def test_newsapi_valid_mock_returns_ready(monkeypatch) -> None:
    monkeypatch.setenv("NEWSAPI_API_KEY", "valid-news-key")
    monkeypatch.setattr(
        "app.acquisition.providers.data_api.newsapi_provider.httpx.AsyncClient",
        fake_get_client(
            {
                "status": "ok",
                "totalResults": 1,
                "articles": [
                    {
                        "source": {"id": "example", "name": "Example News"},
                        "author": "Reporter",
                        "title": "OpenAI headline",
                        "description": "OpenAI summary",
                        "url": "https://example.com/openai",
                        "publishedAt": "2026-06-28T00:00:00Z",
                        "content": "OpenAI content",
                    }
                ],
            }
        ),
    )
    provider = NewsApiProvider(ProviderConfig(provider_id="newsapi", name="NewsAPI", provider_type="data_api", auth_required=True))
    result = run_async(provider.test())
    assert result.ok is True
    assert result.status == "READY"
    assert result.http_status == 200
    assert result.diagnostics["result_count"] == 1
    assert result.diagnostics["validation_query"] == "OpenAI"


def test_newsapi_execution_mock_returns_normalized_items(monkeypatch) -> None:
    monkeypatch.setenv("NEWSAPI_API_KEY", "valid-news-key")
    monkeypatch.setattr(
        "app.acquisition.providers.data_api.newsapi_provider.httpx.AsyncClient",
        fake_get_client(
            {
                "status": "ok",
                "totalResults": 1,
                "articles": [
                    {
                        "source": {"id": "example", "name": "Example News"},
                        "author": "Reporter",
                        "title": "OpenAI headline",
                        "description": "OpenAI summary",
                        "url": "https://example.com/openai",
                        "publishedAt": "2026-06-28T00:00:00Z",
                        "content": "OpenAI content",
                    }
                ],
            }
        ),
    )
    provider = NewsApiProvider(ProviderConfig(provider_id="newsapi", name="NewsAPI", provider_type="data_api", auth_required=True))
    items = run_async(provider.acquire(ProviderRequestFactory.news_request()))
    assert len(items) == 1
    assert items[0].title == "OpenAI headline"
    assert items[0].source_type == "news"
    assert items[0].source_name == "Example News"
    assert items[0].author == "Reporter"


def test_alpha_vantage_missing_key_returns_api_key_required(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.providers.common._default_env_path", lambda: tmp_path / ".env")
    monkeypatch.delenv("ALPHA_VANTAGE_API_KEY", raising=False)
    monkeypatch.delenv("ALPHAVANTAGE_API_KEY", raising=False)
    provider = AlphaVantageProvider(ProviderConfig(provider_id="alpha_vantage", name="Alpha Vantage", provider_type="data_api", auth_required=True))
    result = run_async(provider.test())
    assert result.ok is False
    assert result.status == "API_KEY_REQUIRED"
    assert result.suggested_fix == "Configure ALPHAVANTAGE_API_KEY."


def test_alpha_vantage_valid_mock_returns_ready(monkeypatch) -> None:
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "valid-alpha-key")
    monkeypatch.setattr(
        "app.acquisition.providers.data_api.alphavantage_provider.httpx.AsyncClient",
        fake_get_client({"Global Quote": {"01. symbol": "IBM", "05. price": "100.00", "07. latest trading day": "2026-06-27"}}),
    )
    provider = AlphaVantageProvider(ProviderConfig(provider_id="alpha_vantage", name="Alpha Vantage", provider_type="data_api", auth_required=True))
    result = run_async(provider.test())
    assert result.ok is True
    assert result.status == "READY"
    assert result.diagnostics["validation_symbol"] == "IBM"
    assert result.diagnostics["result_count"] == 1


def test_alpha_vantage_execution_mock_returns_financial_item(monkeypatch) -> None:
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "valid-alpha-key")
    monkeypatch.setattr(
        "app.acquisition.providers.data_api.alphavantage_provider.httpx.AsyncClient",
        fake_get_client({"Global Quote": {"01. symbol": "IBM", "05. price": "100.00", "07. latest trading day": "2026-06-27", "09. change": "1.20", "10. change percent": "1.21%", "06. volume": "5000"}}),
    )
    provider = AlphaVantageProvider(ProviderConfig(provider_id="alpha_vantage", name="Alpha Vantage", provider_type="data_api", auth_required=True))
    items = run_async(provider.acquire(ProviderRequestFactory.financial_request()))
    assert len(items) == 1
    assert items[0].title == "Financial quote for IBM"
    assert items[0].source_type == "financial_data"
    assert items[0].metadata["symbol"] == "IBM"


def test_sec_edgar_requires_contact_email(monkeypatch) -> None:
    monkeypatch.delenv("SEC_EDGAR_CONTACT_EMAIL", raising=False)
    provider = SecEdgarProvider(
        ProviderConfig(
            provider_id="sec_edgar",
            name="SEC EDGAR",
            provider_type="data_api",
            base_url="https://data.sec.gov/submissions/CIK0000320193.json",
            headers={},
        )
    )
    result = run_async(provider.test())
    assert result.ok is False
    assert result.status == "CONFIGURATION_REQUIRED"
    assert "contact email" in result.message.lower()


def test_sec_edgar_contact_email_endpoint_updates_provider() -> None:
    original = registry.get_provider("sec_edgar").model_copy(deep=True)
    try:
        response = client.post(
            "/api/providers/sec_edgar/contact-email",
            json={"contact_email": "chenchunjian91@gmail.com"},
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["ok"] is True
        updated = registry.get_provider("sec_edgar")
        assert updated.headers["User-Agent"] == "UIAP/1.0 chenchunjian91@gmail.com"
        assert updated.metadata["contact_email"] == "chenchunjian91@gmail.com"
    finally:
        registry.upsert_provider(original)


def test_sec_edgar_execute_company_filings_returns_filing_items(monkeypatch) -> None:
    monkeypatch.setattr("app.acquisition.providers.data_api.sec_edgar_provider.httpx.AsyncClient", fake_sec_edgar_client())
    provider = SecEdgarProvider(
        ProviderConfig(
            provider_id="sec_edgar",
            name="SEC EDGAR",
            provider_type="data_api",
            supported_task_types=["company_filings"],
            base_url="https://data.sec.gov/submissions/CIK0000320193.json",
            metadata={"contact_email": "chenchunjian91@gmail.com"},
        )
    )
    items = run_async(provider.execute(ProviderRequestFactory.company_filings_request()))
    assert len(items) == 1
    item = items[0]
    assert item.title == "NVIDIA CORP 10-K filed 2026-03-01"
    assert item.source_name == "SEC EDGAR"
    assert item.source_type == "filing"
    assert item.source_reliability.level == "A"
    assert item.metadata["ticker"] == "NVDA"
    assert item.metadata["cik"] == "0001045810"
    assert item.metadata["accessionNumber"] == "0001045810-26-000001"
    assert item.url == "https://www.sec.gov/Archives/edgar/data/1045810/000104581026000001/nvda-20260131.htm"


def test_public_acquire_company_filings_uses_sec_edgar_when_ready(monkeypatch) -> None:
    monkeypatch.setattr("app.acquisition.providers.data_api.sec_edgar_provider.httpx.AsyncClient", fake_sec_edgar_client())
    original = registry.get_provider("sec_edgar").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.installed = True
    ready.base_url = "https://data.sec.gov/submissions/CIK0000320193.json"
    ready.metadata["contact_email"] = "chenchunjian91@gmail.com"
    registry.upsert_provider(ready)
    try:
        response = client.post(
            "/api/acquire",
            json={
                "task_type": "company_filings",
                "query": "NVDA",
                "preferred_providers": ["sec_edgar"],
                "fallback_enabled": False,
                "max_results": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["provider_id"] == "sec_edgar"
        assert payload["items"][0]["source_type"] == "filing"
        assert payload["items"][0]["metadata"]["ticker"] == "NVDA"
    finally:
        registry.upsert_provider(original)


def test_product_task_executes_decision_workflow_connector_tavily_and_exports(monkeypatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "valid-test-key")
    monkeypatch.setattr(
        "app.acquisition.providers.search.tavily_provider.httpx.AsyncClient",
        fake_tavily_client(
            200,
            {
                "answer": "OpenAI builds AI systems.",
                "results": [
                    {
                        "title": "OpenAI official site",
                        "url": "https://openai.com/",
                        "content": "OpenAI creates AI systems and products.",
                        "score": 0.98,
                    }
                ],
            },
        ),
    )
    original = registry.get_provider("tavily").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.api_key_configured = True
    ready.installed = True
    ready.validation_message = "Provider validation completed successfully."
    registry.upsert_provider(ready)
    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "collect_ai_news",
                "target": "OpenAI",
                "decision_policy": "balanced",
                "preferred_data_sources": ["tavily"],
                "excluded_data_sources": ["newsapi"],
                "limit": 1,
                "output_formats": ["json", "markdown", "html"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["message"] == "Task completed."
        assert payload["decision_trace"]["candidate_sources"][0]["provider_id"] == "tavily"
        assert payload["result"]["provider_id"] == "tavily"
        assert len(payload["result"]["items"]) > 0

        item = payload["result"]["items"][0]
        assert item["title"] == "OpenAI official site"
        assert item["original_url"] == "https://openai.com/"
        assert item["metadata"]["provider_id"] == "tavily"
        assert item["citation"]["retrieved_at"]
        assert Path(item["raw_file_path"]).exists()
        assert "storage\\raw" in item["raw_file_path"] or "storage/raw" in item["raw_file_path"]
        assert Path(item["raw_file_path"]).resolve().is_relative_to(settings.storage_root)
        assert not Path(item["raw_file_path"]).resolve().is_relative_to(LEGACY_BACKEND_STORAGE_ROOT)
        assert Path(item["markdown_file_path"]).exists()
        assert "storage\\normalized" in item["markdown_file_path"] or "storage/normalized" in item["markdown_file_path"]
        assert Path(item["markdown_file_path"]).resolve().is_relative_to(settings.storage_root)

        output_paths = [output["file_path"] for output in payload["result"]["outputs"]]
        assert len(output_paths) == 3
        assert {output["format"] for output in payload["result"]["outputs"]} == {"json", "markdown", "html"}
        for output_path in output_paths:
            assert Path(output_path).exists()
            assert "storage\\outputs" in output_path or "storage/outputs" in output_path
            assert Path(output_path).resolve().is_relative_to(settings.storage_root)
            assert not Path(output_path).resolve().is_relative_to(LEGACY_BACKEND_STORAGE_ROOT)

        outputs = client.get("/api/outputs")
        assert outputs.status_code == 200
        output = next(record for record in outputs.json() if record["run_id"] == payload["run_id"])
        assert output["task_id"] == payload["task_id"]
        assert output["intent"] == "collect_ai_news"
        assert output["target"] == "OpenAI"
        assert output["provider_id"] == "tavily"
        assert output["run_created_at"]
        assert output["retrieved_at_start"]
        assert output["retrieved_at_end"]
    finally:
        registry.upsert_provider(original)


def test_product_task_submit_uses_newsapi_when_ready(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", tmp_path / "provider_state.json")
    monkeypatch.setenv("NEWSAPI_API_KEY", "valid-news-key")
    monkeypatch.setattr(
        "app.acquisition.providers.data_api.newsapi_provider.httpx.AsyncClient",
        fake_get_client(
            {
                "status": "ok",
                "totalResults": 1,
                "articles": [
                    {
                        "source": {"id": "example", "name": "Example News"},
                        "author": "Reporter",
                        "title": "OpenAI headline",
                        "description": "OpenAI summary",
                        "url": "https://example.com/openai",
                        "publishedAt": "2026-06-28T00:00:00Z",
                        "content": "OpenAI content",
                    }
                ],
            }
        ),
    )
    original = registry.get_provider("newsapi").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.api_key_configured = True
    ready.installed = True
    ready.validation_message = "Provider validation completed successfully."
    registry.upsert_provider(ready)
    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "collect_ai_news",
                "target": "OpenAI",
                "preferred_data_sources": ["newsapi"],
                "excluded_data_sources": ["tavily", "test_custom_api"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["result"]["provider_id"] == "newsapi"
        assert payload["result"]["items"][0]["source_type"] == "news"
    finally:
        registry.upsert_provider(original)


def test_product_task_submit_uses_alpha_vantage_when_ready(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", tmp_path / "provider_state.json")
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "valid-alpha-key")
    monkeypatch.setattr(
        "app.acquisition.providers.data_api.alphavantage_provider.httpx.AsyncClient",
        fake_get_client({"Global Quote": {"01. symbol": "IBM", "05. price": "100.00", "07. latest trading day": "2026-06-27", "09. change": "1.20", "10. change percent": "1.21%", "06. volume": "5000"}}),
    )
    original = registry.get_provider("alpha_vantage").model_copy(deep=True)
    ready = original.model_copy(deep=True)
    ready.lifecycle_state = "READY"
    ready.health_status = "ready"
    ready.api_key_configured = True
    ready.installed = True
    ready.validation_message = "Provider validation completed successfully."
    registry.upsert_provider(ready)
    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "fetch_financial_data",
                "target": "IBM",
                "preferred_data_sources": ["alpha_vantage"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "completed"
        assert payload["result"]["provider_id"] == "alpha_vantage"
        assert payload["result"]["items"][0]["source_type"] == "financial_data"
    finally:
        registry.upsert_provider(original)


def fake_tavily_client(status_code: int, payload: dict):
    class FakeResponse:
        def __init__(self) -> None:
            self.status_code = status_code
            import json

            self.text = json.dumps(payload)

        def json(self):
            return payload

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb) -> None:
            return None

        async def post(self, *args, **kwargs):
            return FakeResponse()

    return FakeClient


def firecrawl_success_payload() -> dict:
    return {
        "success": True,
        "data": {
            "markdown": "# Example Domain\n\nThis domain is for use in illustrative examples.",
            "html": "<html><head><title>Example Domain</title></head><body><h1>Example Domain</h1></body></html>",
            "metadata": {"title": "Example Domain", "sourceURL": "https://example.com"},
        },
    }


def fake_firecrawl_client(status_code: int, payload: dict):
    class FakeResponse:
        def __init__(self) -> None:
            self.status_code = status_code
            import json

            self.text = json.dumps(payload)

        def json(self):
            return payload

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb) -> None:
            return None

        async def post(self, *args, **kwargs):
            return FakeResponse()

    return FakeClient


def fake_crawl4ai_module(browser_missing: bool = False, html: str | None = None, markdown: str | None = None, metadata: dict | None = None):
    module = ModuleType("crawl4ai")
    module.__version__ = "0.7.0"
    result_html = html or "<html><head><title>Example Domain</title></head><body><h1>Example Domain</h1></body></html>"
    result_metadata = metadata or {"title": "Example Domain"}
    result_markdown = markdown or "# Example Domain\n\nThis domain is for use in illustrative examples."

    class FakeCrawlResult:
        success = True
        metadata = result_metadata
        markdown = result_markdown
        html = result_html
        cleaned_html = result_html
        status_code = 200

    class FakeAsyncWebCrawler:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return None

        async def arun(self, *args, **kwargs):
            if browser_missing:
                raise RuntimeError("BrowserType.launch: Executable doesn't exist. Please run: python -m playwright install chromium")
            return FakeCrawlResult()

    module.AsyncWebCrawler = FakeAsyncWebCrawler
    return module


def install_fake_playwright(monkeypatch, browser_missing: bool = False):
    playwright_module = ModuleType("playwright")
    async_api_module = ModuleType("playwright.async_api")

    class FakeResponse:
        status = 200

    class FakePage:
        url = "https://example.com/final"

        async def goto(self, *args, **kwargs):
            return FakeResponse()

        async def title(self):
            return "Example Domain"

        async def content(self):
            return "<html><head><title>Example Domain</title></head><body>Example</body></html>"

        async def screenshot(self, path: str, full_page: bool = True):
            Path(path).write_bytes(b"fake-png")

    class FakeBrowser:
        async def new_page(self):
            return FakePage()

        async def close(self):
            return None

    class FakeChromium:
        async def launch(self, *args, **kwargs):
            if browser_missing:
                raise RuntimeError("Executable doesn't exist at chromium. Please run: python -m playwright install chromium")
            return FakeBrowser()

    class FakePlaywright:
        chromium = FakeChromium()

    class FakeAsyncPlaywrightContext:
        async def __aenter__(self):
            return FakePlaywright()

        async def __aexit__(self, exc_type, exc, tb):
            return None

    def async_playwright():
        return FakeAsyncPlaywrightContext()

    async_api_module.async_playwright = async_playwright
    monkeypatch.setitem(__import__("sys").modules, "playwright", playwright_module)
    monkeypatch.setitem(__import__("sys").modules, "playwright.async_api", async_api_module)


def fake_browser_use_module():
    module = ModuleType("browser_use")
    module.__version__ = "0.1.0"

    class Agent:
        pass

    module.Agent = Agent
    return module


def fake_sec_edgar_client():
    class FakeResponse:
        def __init__(self, payload: dict, status_code: int = 200) -> None:
            self.status_code = status_code
            self._payload = payload
            import json

            self.text = json.dumps(payload)

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb) -> None:
            return None

        async def get(self, url, *args, **kwargs):
            if "company_tickers.json" in url:
                return FakeResponse(
                    {
                        "0": {"cik_str": 1045810, "ticker": "NVDA", "title": "NVIDIA CORP"},
                        "1": {"cik_str": 320193, "ticker": "AAPL", "title": "Apple Inc."},
                    }
                )
            return FakeResponse(
                {
                    "cik": "1045810",
                    "name": "NVIDIA CORP",
                    "filings": {
                        "recent": {
                            "accessionNumber": ["0001045810-26-000001"],
                            "filingDate": ["2026-03-01"],
                            "form": ["10-K"],
                            "primaryDocument": ["nvda-20260131.htm"],
                            "primaryDocDescription": ["Annual report"],
                        }
                    },
                }
            )

    return FakeClient


def fake_timeout_client(message: str):
    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb) -> None:
            return None

        async def get(self, *args, **kwargs):
            import httpx

            raise httpx.TimeoutException(message)

    return FakeClient


def fake_get_client(payload: dict, status_code: int = 200):
    class FakeResponse:
        def __init__(self) -> None:
            self.status_code = status_code
            import json

            self.text = json.dumps(payload)

        def json(self):
            return payload

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb) -> None:
            return None

        async def get(self, *args, **kwargs):
            return FakeResponse()

    return FakeClient


class ProviderRequestFactory:
    @staticmethod
    def web_search_request():
        from app.acquisition.schemas import AcquisitionRequest

        return AcquisitionRequest(task_type="web_search", query="OpenAI", max_results=1, language="en")

    @staticmethod
    def web_crawl_request(urls: list[str] | None = None, query: str | None = None):
        from app.acquisition.schemas import AcquisitionRequest

        request_urls = urls or ["https://example.com"]
        return AcquisitionRequest(task_type="web_crawl", urls=request_urls, query=query or request_urls[0], max_results=1, max_pages=1, language="en")

    @staticmethod
    def company_filings_request():
        from app.acquisition.schemas import AcquisitionRequest

        return AcquisitionRequest(task_type="company_filings", query="NVDA", symbols=["NVDA"], max_results=1, language="en")

    @staticmethod
    def browser_task_request():
        from app.acquisition.schemas import AcquisitionRequest

        return AcquisitionRequest(task_type="browser_task", query="https://example.com", urls=["https://example.com"], max_results=1, language="en")

    @staticmethod
    def news_request():
        from app.acquisition.schemas import AcquisitionRequest

        return AcquisitionRequest(task_type="news_search", query="OpenAI", max_results=1, language="en")

    @staticmethod
    def financial_request():
        from app.acquisition.schemas import AcquisitionRequest

        return AcquisitionRequest(task_type="financial_data", query="IBM", max_results=1)


def run_async(coro):
    import asyncio

    return asyncio.run(coro)
