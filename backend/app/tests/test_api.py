from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.acquisition.lifecycle import save_provider_api_key
from app.acquisition.schemas import ProviderConfig
from app.acquisition.tool_diagnostics import diagnose_tool_provider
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


def test_public_acquire_requires_ready_real_provider() -> None:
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
    assert payload["status"] == "failed"
    assert payload["items"] == []
    assert "Provider: NewsAPI" in payload["errors"][0]
    assert "Status: API_KEY_REQUIRED" in payload["errors"][0]
    assert "Please configure an API key." in payload["errors"][0]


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


def test_provider_health_dashboard_data() -> None:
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


def test_provider_install_requires_confirmation() -> None:
    response = client.post("/api/providers/scrapy/install", json={"confirm": False})
    assert response.status_code == 200
    payload = response.json()
    assert payload["ok"] is False
    assert payload["status"] == "CONFIRMATION_REQUIRED"


def test_product_task_submit_returns_setup_required_without_fake_data() -> None:
    route_paths = {getattr(route, "path", "") for route in app.routes}
    assert "/api/tasks/submit" in route_paths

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
    assert payload["decision_trace"]["candidate_sources"]
    assert payload["status"] in {"setup_required", "completed"}
    if payload["status"] == "setup_required":
        assert payload["result"]["items"] == []
        assert "Provider:" in payload["message"]


def test_source_catalog_and_quota_apis() -> None:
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


def test_user_added_provider_participates_in_decision_scoring() -> None:
    provider_id = "test_decision_provider"
    client.post(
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
    response = client.post(
        "/api/decision/simulate",
        json={"intent": "collect_ai_news", "decision_policy": "balanced", "preferred_data_sources": [provider_id]},
    )
    assert response.status_code == 200
    candidates = response.json()["candidate_sources"]
    assert any(candidate["provider_id"] == provider_id for candidate in candidates)
    client.delete(f"/api/providers/{provider_id}")
