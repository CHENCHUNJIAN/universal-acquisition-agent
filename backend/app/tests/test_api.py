from fastapi.testclient import TestClient

from app.acquisition.lifecycle import save_provider_api_key
from app.acquisition.schemas import ProviderConfig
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
