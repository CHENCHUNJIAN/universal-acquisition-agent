from fastapi.testclient import TestClient
import pytest

from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderConfig, utc_now
from app.acquisition.providers.common import ProviderUnavailableError
from app.acquisition.providers.crawl.crawl4ai_provider import Crawl4AiProvider
from app.acquisition.providers.data_api.alphavantage_provider import AlphaVantageProvider
from app.acquisition.providers.data_api.newsapi_provider import NewsApiProvider
from app.acquisition.providers.data_api.sec_edgar_provider import SecEdgarProvider
from app.acquisition.providers.search.tavily_provider import TavilyProvider
from app.acquisition.registry import registry
from app.core.config import settings
from app.main import app


client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_provider_state(monkeypatch, tmp_path):
    monkeypatch.setattr("app.acquisition.lifecycle.PROVIDER_STATE_PATH", tmp_path / "provider_state.json")
    from app.acquisition import lifecycle

    original_find_spec = lifecycle.importlib.util.find_spec

    def fake_find_spec(module_name: str):
        if module_name == "crawl4ai":
            return object()
        return original_find_spec(module_name)

    monkeypatch.setattr(lifecycle.importlib.util, "find_spec", fake_find_spec)
    try:
        custom = registry.get_provider("test_custom_api").model_copy(deep=True)
    except KeyError:
        custom = None
    if custom:
        disabled = custom.model_copy(deep=True)
        disabled.enabled = False
        registry.upsert_provider(disabled)
    try:
        yield
    finally:
        if custom:
            registry.upsert_provider(custom)


def test_product_task_preferred_data_source_reaches_execution(monkeypatch) -> None:
    originals = _snapshot("tavily", "newsapi")
    monkeypatch.setenv("TAVILY_API_KEY", "valid-tavily-key")
    monkeypatch.setenv("NEWSAPI_API_KEY", "valid-news-key")
    monkeypatch.setattr("httpx.AsyncClient", _fake_http_client())
    _make_ready("tavily", reliability_level="A", cost_profile={"cost_per_request": 0}, latency_profile={"avg_ms": 100})
    _make_ready("newsapi", reliability_level="B", cost_profile={"cost_per_request": 0.005}, latency_profile={"avg_ms": 900})

    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "collect_ai_news",
                "target": "OpenAI",
                "decision_policy": "balanced",
                "preferred_data_sources": ["tavily"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        payload = response.json()

        assert response.status_code == 200
        assert payload["status"] == "completed"
        tavily_candidate = _candidate(payload, "tavily")
        assert tavily_candidate["selected"] is True
        assert tavily_candidate["factor_scores"]["user_preference"] == 100
        assert payload["result"]["provider_id"] == "tavily"
        assert _trace(payload, "tavily", "completed")["attempted_provider_id"] == "tavily"
        assert _trace(payload, "tavily", "completed")["decision_policy"] == "balanced"
    finally:
        _restore(originals)


def test_product_task_intent_matrix_calls_configured_providers(monkeypatch) -> None:
    originals = _snapshot("tavily", "newsapi", "alpha_vantage", "crawl4ai", "firecrawl", "youtube", "podcast")
    monkeypatch.setenv("TAVILY_API_KEY", "valid-tavily-key")
    monkeypatch.setenv("NEWSAPI_API_KEY", "valid-news-key")
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "valid-alpha-key")
    calls: list[tuple[str, str | None, str]] = []

    async def fake_execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        calls.append((self.config.provider_id, request.metadata.get("intent"), request.task_type))
        url = request.urls[0] if request.urls else f"https://example.com/{self.config.provider_id}"
        return [
            AcquisitionItem(
                item_id=f"{self.config.provider_id}_{request.metadata.get('intent') or request.task_type}",
                title=f"{self.config.name} result",
                url=url,
                original_url=url,
                source_name=self.config.name,
                source_type=request.task_type,
                content="verified configured provider execution",
                retrieved_at=utc_now(),
                metadata={"provider_id": self.config.provider_id, "intent": request.metadata.get("intent")},
            )
        ]

    monkeypatch.setattr(TavilyProvider, "execute", fake_execute)
    monkeypatch.setattr(NewsApiProvider, "execute", fake_execute)
    monkeypatch.setattr(AlphaVantageProvider, "execute", fake_execute)
    monkeypatch.setattr(Crawl4AiProvider, "execute", fake_execute)
    _make_ready("tavily")
    _make_ready("newsapi")
    _make_ready("alpha_vantage")
    _make_ready("crawl4ai")
    _make_setup_required("firecrawl", "API_KEY_REQUIRED")
    _make_setup_required("youtube", "CONFIGURATION_REQUIRED")
    _make_setup_required("podcast", "CONFIGURATION_REQUIRED")

    cases = [
        ("collect_ai_news", "AI agent infrastructure", "newsapi", "news_search", {}),
        ("research_ai_company", "OpenAI", "tavily", "web_search", {}),
        ("research_ai_model", "GPT-5", "tavily", "web_search", {}),
        ("research_ai_product", "Cursor coding agent", "tavily", "web_search", {}),
        ("research_ai_paper", "agentic retrieval", "tavily", "web_search", {}),
        ("research_ai_policy", "AI regulation", "tavily", "web_search", {}),
        ("research_ai_investment", "AI infrastructure funding", "tavily", "web_search", {}),
        ("research_topic", "enterprise AI adoption", "tavily", "web_search", {}),
        ("crawl_url", "https://example.com", "crawl4ai", "web_crawl", {"urls": ["https://example.com"]}),
        ("fetch_financial_data", "IBM", "alpha_vantage", "financial_data", {}),
    ]

    try:
        for intent, target, expected_provider, expected_task_type, extra_payload in cases:
            response = client.post(
                "/api/tasks/submit",
                json={
                    "intent": intent,
                    "target": target,
                    "limit": 1,
                    "output_formats": ["json"],
                    **extra_payload,
                },
            )
            payload = response.json()
            assert response.status_code == 200
            assert payload["status"] == "completed"
            assert payload["result"]["provider_id"] == expected_provider
            assert payload["result"]["task_type"] == expected_task_type
            assert _trace(payload, expected_provider, "completed")["attempted_provider_id"] == expected_provider

        media_response = client.post(
            "/api/tasks/submit",
            json={"intent": "collect_media", "target": "OpenAI video", "limit": 1, "output_formats": ["json"]},
        )
        media_payload = media_response.json()
        assert media_response.status_code == 200
        assert media_payload["status"] == "setup_required"
        assert media_payload["result"]["items"] == []
        assert all(item["metadata"].get("fake_mode") is not True for item in media_payload["result"]["items"])
        assert any(entry["provider_id"] == "youtube" for entry in media_payload["result"]["execution_trace"])
        assert any(entry.get("skipped_provider_id") == "youtube" for entry in media_payload["result"]["execution_trace"])

        called = {(provider_id, intent, task_type) for provider_id, intent, task_type in calls}
        for intent, _, expected_provider, expected_task_type, _ in cases:
            assert (expected_provider, intent, expected_task_type) in called
    finally:
        _restore(originals)


def test_decision_policy_manual_preferred_provider_controls_product_execution(monkeypatch) -> None:
    originals = _snapshot("tavily", "newsapi")
    monkeypatch.setenv("TAVILY_API_KEY", "valid-tavily-key")
    monkeypatch.setenv("NEWSAPI_API_KEY", "valid-news-key")
    calls: list[str] = []

    async def fake_execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        calls.append(self.config.provider_id)
        return [
            AcquisitionItem(
                item_id=f"{self.config.provider_id}_{request.task_type}",
                title=f"{self.config.name} result",
                url=f"https://example.com/{self.config.provider_id}",
                original_url=f"https://example.com/{self.config.provider_id}",
                source_name=self.config.name,
                source_type=request.task_type,
                content="policy preferred provider execution",
                retrieved_at=utc_now(),
                metadata={"provider_id": self.config.provider_id},
            )
        ]

    monkeypatch.setattr(TavilyProvider, "execute", fake_execute)
    monkeypatch.setattr(NewsApiProvider, "execute", fake_execute)
    _make_ready("tavily", reliability_level="B", cost_profile={"cost_per_request": 0.01}, latency_profile={"avg_ms": 1200})
    _make_ready("newsapi", reliability_level="B", cost_profile={"cost_per_request": 0}, latency_profile={"avg_ms": 500})
    policy_id = "test_manual_tavily_policy"

    try:
        create = client.post(
            "/api/decision/policies",
            json={
                "policy_id": policy_id,
                "name": "Manual Tavily Policy",
                "description": "Test manual provider preference from Decision Policy.",
                "scope": {},
                "weights": {
                    "intent_match": 25,
                    "capability_match": 20,
                    "source_reliability": 15,
                    "freshness": 10,
                    "provider_health": 10,
                    "quota_available": 8,
                    "cost": 5,
                    "latency": 5,
                    "user_preference": 80,
                    "authorization_status": 0,
                },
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
            },
        )
        assert create.status_code == 200

        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "collect_ai_news",
                "target": "OpenAI",
                "decision_policy": policy_id,
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        payload = response.json()
        assert response.status_code == 200
        assert payload["status"] == "completed"
        assert payload["decision_trace"]["selected_policy"] == policy_id
        assert _candidate(payload, "tavily")["selected"] is True
        assert _candidate(payload, "tavily")["factor_scores"]["user_preference"] == 100
        assert payload["result"]["provider_id"] == "tavily"
        assert calls == ["tavily"]
    finally:
        client.delete(f"/api/decision/policies/{policy_id}")
        _restore(originals)


def test_capability_runtime_default_off_keeps_research_ai_company_legacy_path(monkeypatch) -> None:
    originals = _snapshot("tavily", "sec_edgar", "alpha_vantage", "crawl4ai")
    monkeypatch.setattr(settings, "capability_runtime_enabled", False)
    calls: list[tuple[str, str]] = []

    async def fake_execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        calls.append((self.config.provider_id, request.task_type))
        return [_item(self.config.provider_id, request)]

    async def forbidden_execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        raise AssertionError(f"{self.config.provider_id} should not execute when capability runtime is disabled")

    monkeypatch.setattr(TavilyProvider, "execute", fake_execute)
    monkeypatch.setattr(SecEdgarProvider, "execute", forbidden_execute)
    monkeypatch.setattr(AlphaVantageProvider, "execute", forbidden_execute)
    monkeypatch.setattr(Crawl4AiProvider, "execute", forbidden_execute)
    _make_ready("tavily")
    _make_ready("sec_edgar")
    _make_ready("alpha_vantage")
    _make_ready("crawl4ai")

    try:
        response = client.post(
            "/api/tasks/submit",
            json={"intent": "research_ai_company", "target": "OpenAI", "limit": 1, "output_formats": ["json"]},
        )
        payload = response.json()
        assert response.status_code == 200
        assert payload["status"] == "completed"
        assert payload["result"]["task_type"] == "web_search"
        assert payload["result"]["provider_id"] == "tavily"
        assert payload["decision_trace"].get("capability_runtime") is not True
        assert calls == [("tavily", "web_search")]
        assert all(entry.get("capability_id") is None for entry in payload["result"]["execution_trace"])
    finally:
        _restore(originals)


def test_capability_runtime_enabled_runs_company_research_required_capabilities(monkeypatch) -> None:
    originals = _snapshot("tavily", "sec_edgar", "alpha_vantage", "crawl4ai")
    monkeypatch.setattr(settings, "capability_runtime_enabled", True)
    calls: list[tuple[str, str]] = []

    async def fake_execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        calls.append((self.config.provider_id, request.task_type))
        return [_item(self.config.provider_id, request)]

    monkeypatch.setattr(TavilyProvider, "execute", fake_execute)
    monkeypatch.setattr(SecEdgarProvider, "execute", fake_execute)
    monkeypatch.setattr(AlphaVantageProvider, "execute", fake_execute)
    monkeypatch.setattr(Crawl4AiProvider, "execute", fake_execute)
    _make_ready("tavily")
    _make_ready("sec_edgar")
    _make_ready("alpha_vantage")
    _make_ready("crawl4ai")

    try:
        response = client.post(
            "/api/tasks/submit",
            json={"intent": "research_ai_company", "target": "OpenAI", "limit": 1, "output_formats": ["json"]},
        )
        payload = response.json()
        assert response.status_code == 200
        assert payload["status"] == "completed"
        assert payload["decision_trace"]["capability_runtime"] is True
        assert payload["decision_trace"]["selected_workflow"] == "company_research"
        assert payload["result"]["task_type"] == "company_research"
        assert calls == [
            ("tavily", "web_search"),
            ("sec_edgar", "company_filings"),
            ("alpha_vantage", "financial_data"),
        ]
        capability_ids = {entry["capability_id"] for entry in payload["result"]["execution_trace"]}
        assert {"search", "official_filing", "financial_snapshot", "crawl_url"} <= capability_ids
        assert _capability_trace(payload, "search")["capability_items_count"] == 1
        assert _capability_trace(payload, "official_filing")["capability_required"] is True
        assert _capability_trace(payload, "financial_snapshot")["capability_status"] == "completed"
        assert _capability_trace(payload, "crawl_url")["capability_status"] == "skipped"
        assert len(payload["result"]["items"]) == 3
    finally:
        _restore(originals)


def test_capability_runtime_optional_crawl_failure_does_not_fail_company_research(monkeypatch) -> None:
    originals = _snapshot("tavily", "sec_edgar", "alpha_vantage", "crawl4ai", "firecrawl")
    monkeypatch.setattr(settings, "capability_runtime_enabled", True)

    async def fake_execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return [_item(self.config.provider_id, request)]

    async def failing_crawl(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        raise ProviderUnavailableError("crawl optional failure", diagnostics={"test": "optional_crawl"}, status="failed")

    monkeypatch.setattr(TavilyProvider, "execute", fake_execute)
    monkeypatch.setattr(SecEdgarProvider, "execute", fake_execute)
    monkeypatch.setattr(AlphaVantageProvider, "execute", fake_execute)
    monkeypatch.setattr(Crawl4AiProvider, "execute", failing_crawl)
    _make_ready("tavily")
    _make_ready("sec_edgar")
    _make_ready("alpha_vantage")
    _make_ready("crawl4ai")
    _make_setup_required("firecrawl", "API_KEY_REQUIRED")

    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "research_ai_company",
                "target": "OpenAI",
                "urls": ["https://example.com/company"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        payload = response.json()
        assert response.status_code == 200
        assert payload["status"] == "completed"
        assert payload["result"]["task_type"] == "company_research"
        assert len(payload["result"]["items"]) == 3
        crawl_trace = _capability_trace(payload, "crawl_url")
        assert crawl_trace["status"] == "failed"
        assert crawl_trace["capability_required"] is False
        assert crawl_trace["capability_status"] == "failed"
        assert "crawl optional failure" in crawl_trace["capability_error"]
    finally:
        _restore(originals)


def test_product_task_excluded_data_source_is_not_executed(monkeypatch) -> None:
    originals = _snapshot("tavily", "newsapi")
    monkeypatch.setenv("TAVILY_API_KEY", "valid-tavily-key")
    monkeypatch.setenv("NEWSAPI_API_KEY", "valid-news-key")
    monkeypatch.setattr("httpx.AsyncClient", _fake_http_client(get_raises=AssertionError("newsapi must not execute")))
    _make_ready("tavily", reliability_level="B", cost_profile={"cost_per_request": 0.01}, latency_profile={"avg_ms": 1200})
    _make_ready("newsapi", reliability_level="A", cost_profile={"cost_per_request": 0}, latency_profile={"avg_ms": 100})

    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "collect_ai_news",
                "target": "OpenAI",
                "excluded_data_sources": ["newsapi"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        payload = response.json()

        assert response.status_code == 200
        assert payload["status"] == "completed"
        assert "newsapi" not in _selected_candidate_ids(payload)
        assert payload["result"]["provider_id"] == "tavily"
        excluded_trace = _trace(payload, "newsapi", "skipped")
        assert excluded_trace["skipped_provider_id"] == "newsapi"
        assert "excluded" in excluded_trace["skip_reason"]
        assert _trace(payload, "tavily", "completed")
    finally:
        _restore(originals)


def test_product_task_decision_policy_changes_scoring_and_selection(monkeypatch) -> None:
    originals = _snapshot("tavily", "newsapi")
    monkeypatch.setenv("TAVILY_API_KEY", "valid-tavily-key")
    monkeypatch.setenv("NEWSAPI_API_KEY", "valid-news-key")
    monkeypatch.setattr("httpx.AsyncClient", _fake_http_client())
    _make_ready("tavily", reliability_level="A", cost_profile={"cost_per_request": 0.05}, latency_profile={"avg_ms": 2200})
    _make_ready("newsapi", reliability_level="B", cost_profile={"cost_per_request": 0}, latency_profile={"avg_ms": 500})

    try:
        payloads = {}
        for policy in ("balanced", "speed_first", "reliability_first"):
            response = client.post(
                "/api/tasks/submit",
                json={
                    "intent": "collect_ai_news",
                    "target": "OpenAI",
                    "decision_policy": policy,
                    "limit": 1,
                    "output_formats": ["json"],
                },
            )
            assert response.status_code == 200
            payloads[policy] = response.json()
            assert payloads[policy]["decision_trace"]["selected_policy"] == policy
            assert payloads[policy]["result"]["execution_trace"][-1]["decision_policy"] == policy
            assert _selected_candidate_ids(payloads[policy])[0] == payloads[policy]["result"]["provider_id"]

        tavily_scores = {policy: _candidate(payload, "tavily")["score"] for policy, payload in payloads.items()}
        assert len(set(tavily_scores.values())) > 1
        assert _selected_candidate_ids(payloads["speed_first"])[0] == "newsapi"
        assert _selected_candidate_ids(payloads["reliability_first"])[0] == "tavily"
    finally:
        _restore(originals)


def test_setup_required_provider_is_skipped_before_fallback_execution(monkeypatch) -> None:
    originals = _snapshot("serpapi", "tavily")
    monkeypatch.delenv("SERPAPI_API_KEY", raising=False)
    monkeypatch.setenv("TAVILY_API_KEY", "valid-tavily-key")
    monkeypatch.setattr("httpx.AsyncClient", _fake_http_client())
    _make_ready("tavily", reliability_level="D", cost_profile={"cost_per_request": 0.5}, latency_profile={"avg_ms": 4900})
    serpapi = registry.get_provider("serpapi").model_copy(deep=True)
    serpapi.reliability_level = "A"
    serpapi.cost_profile = {"cost_per_request": 0}
    serpapi.latency_profile = {"avg_ms": 100}
    serpapi.required_env_vars = ["MISSING_SERPAPI_TEST_KEY"]
    serpapi.lifecycle_state = "API_KEY_REQUIRED"
    serpapi.health_status = "api_key_required"
    serpapi.api_key_configured = False
    registry.upsert_provider(serpapi)

    try:
        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "research_ai_company",
                "target": "OpenAI",
                "preferred_data_sources": ["serpapi"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        payload = response.json()

        assert response.status_code == 200
        assert payload["status"] == "completed"
        assert all(candidate["provider_id"] != "serpapi" or not candidate["selected"] for candidate in payload["decision_trace"]["candidate_sources"])
        assert any("serpapi: not Product-ready" in warning for warning in payload["decision_trace"]["warnings"])
        assert payload["result"]["provider_id"] == "tavily"
        serpapi_trace = _trace(payload, "serpapi", "skipped")
        assert serpapi_trace["skipped_provider_id"] == "serpapi"
        assert serpapi_trace["provider_lifecycle_state"] in {"API_KEY_REQUIRED", "INSTALLED"}
        assert serpapi_trace["diagnostics"]["product_ready"] is False
        assert _trace(payload, "tavily", "completed")["attempted_provider_id"] == "tavily"
    finally:
        _restore(originals)


def test_selected_provider_failure_executes_successful_fallback(monkeypatch) -> None:
    originals = _snapshot("newsapi", "tavily")
    monkeypatch.setenv("NEWSAPI_API_KEY", "valid-news-key")
    monkeypatch.setenv("TAVILY_API_KEY", "valid-tavily-key")
    monkeypatch.setattr(
        "httpx.AsyncClient",
        _fake_http_client(get_payload={"status": "error", "message": "upstream failed"}, get_status_code=500),
    )
    _make_ready("newsapi", reliability_level="A", cost_profile={"cost_per_request": 0}, latency_profile={"avg_ms": 100})
    _make_ready("tavily", reliability_level="B", cost_profile={"cost_per_request": 0.01}, latency_profile={"avg_ms": 1200})

    try:
        response = client.post(
            "/api/tasks/submit",
            json={"intent": "collect_ai_news", "target": "OpenAI", "limit": 1, "output_formats": ["json"]},
        )
        payload = response.json()

        assert response.status_code == 200
        assert payload["status"] == "completed"
        assert _selected_candidate_ids(payload)[0] == "newsapi"
        assert "tavily" in payload["decision_trace"]["fallback_plan"]
        assert payload["result"]["provider_id"] == "tavily"
        failed = _trace(payload, "newsapi", "failed")
        assert failed["fallback_to"] == "tavily"
        completed = _trace(payload, "tavily", "completed")
        assert completed["fallback_from"] == "newsapi"
        assert completed["selected_provider_id"] == "newsapi"
    finally:
        _restore(originals)


def test_fake_provider_is_isolated_from_product_api(monkeypatch) -> None:
    provider_id = "fake_product_probe"
    originals = _snapshot("tavily")
    monkeypatch.setenv("TAVILY_API_KEY", "valid-tavily-key")
    monkeypatch.setattr("httpx.AsyncClient", _fake_http_client())
    _make_ready("tavily")
    fake_provider = ProviderConfig(
        provider_id=provider_id,
        name="Fake Product Probe",
        provider_type="fake",
        enabled=True,
        priority=1,
        supported_task_types=["news_search"],
        supported_intents=["collect_ai_news"],
        supported_capabilities=["acquire_news"],
        reliability_level="A",
        fake_mode=True,
        lifecycle_state="READY",
        health_status="ready",
    )
    registry.upsert_provider(fake_provider)

    try:
        developer_response = client.post(
            "/api/developer/testing/fake-providers/acquire",
            json={"task_type": "news_search", "query": "OpenAI", "max_results": 1, "output_formats": ["json"]},
        )
        assert developer_response.status_code == 200
        assert developer_response.json()["items"][0]["metadata"]["fake_mode"] is True

        response = client.post(
            "/api/tasks/submit",
            json={
                "intent": "collect_ai_news",
                "target": "OpenAI",
                "preferred_data_sources": [provider_id, "tavily"],
                "limit": 1,
                "output_formats": ["json"],
            },
        )
        payload = response.json()

        assert response.status_code == 200
        assert payload["status"] == "completed"
        assert provider_id not in {candidate["provider_id"] for candidate in payload["decision_trace"]["candidate_sources"]}
        assert payload["result"]["provider_id"] == "tavily"
        assert all(item["metadata"].get("fake_mode") is not True for item in payload["result"]["items"])
        assert _trace(payload, provider_id, "skipped")["skipped_provider_id"] == provider_id
    finally:
        registry.delete_provider(provider_id)
        _restore(originals)


def _snapshot(*provider_ids: str) -> dict[str, ProviderConfig]:
    return {provider_id: registry.get_provider(provider_id).model_copy(deep=True) for provider_id in provider_ids}


def _restore(providers: dict[str, ProviderConfig]) -> None:
    for provider in providers.values():
        registry._providers[provider.provider_id] = provider.model_copy(deep=True)


def _make_ready(provider_id: str, **updates) -> ProviderConfig:
    provider = registry.get_provider(provider_id).model_copy(deep=True)
    for key, value in updates.items():
        setattr(provider, key, value)
    provider.lifecycle_state = "READY"
    provider.health_status = "ready"
    provider.installed = True
    provider.api_key_configured = True
    provider.validation_message = "Provider validation completed successfully."
    return registry.upsert_provider(provider)


def _make_setup_required(provider_id: str, state: str) -> ProviderConfig:
    provider = registry.get_provider(provider_id).model_copy(deep=True)
    provider.lifecycle_state = state
    provider.health_status = state.lower()
    provider.installed = False
    provider.validation_message = "Provider setup is required for this test."
    provider.validation_expires_at = None
    return registry.upsert_provider(provider)


def _item(provider_id: str, request: AcquisitionRequest) -> AcquisitionItem:
    url = request.urls[0] if request.urls else f"https://example.com/{provider_id}/{request.task_type}"
    return AcquisitionItem(
        item_id=f"{provider_id}_{request.task_type}",
        title=f"{provider_id} {request.task_type}",
        url=url,
        original_url=url,
        source_name=provider_id,
        source_type=request.task_type,
        content=f"{provider_id} content",
        retrieved_at=utc_now(),
        metadata={"provider_id": provider_id, "capability_id": request.metadata.get("capability_id")},
    )


def _candidate(payload: dict, provider_id: str) -> dict:
    return next(candidate for candidate in payload["decision_trace"]["candidate_sources"] if candidate["provider_id"] == provider_id)


def _selected_candidate_ids(payload: dict) -> list[str]:
    return [candidate["provider_id"] for candidate in payload["decision_trace"]["candidate_sources"] if candidate["selected"]]


def _trace(payload: dict, provider_id: str, status: str) -> dict:
    return next(
        entry
        for entry in payload["result"]["execution_trace"]
        if entry["provider_id"] == provider_id and entry["status"] == status
    )


def _capability_trace(payload: dict, capability_id: str) -> dict:
    return next(entry for entry in payload["result"]["execution_trace"] if entry["capability_id"] == capability_id)


def _fake_http_client(
    *,
    post_payload: dict | None = None,
    post_status_code: int = 200,
    get_payload: dict | None = None,
    get_status_code: int = 200,
    get_raises: Exception | None = None,
    post_raises: Exception | None = None,
):
    post_payload = post_payload or _tavily_payload()
    get_payload = get_payload or _newsapi_payload()

    class FakeResponse:
        def __init__(self, payload: dict, status_code: int) -> None:
            self.status_code = status_code
            import json

            self.text = json.dumps(payload)
            self._payload = payload

        def json(self):
            return self._payload

    class FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb) -> None:
            return None

        async def post(self, *args, **kwargs):
            if post_raises:
                raise post_raises
            return FakeResponse(post_payload, post_status_code)

        async def get(self, *args, **kwargs):
            if get_raises:
                raise get_raises
            return FakeResponse(get_payload, get_status_code)

    return FakeClient


def _tavily_payload() -> dict:
    return {
        "answer": "OpenAI builds AI systems.",
        "results": [{"title": "OpenAI", "url": "https://openai.com/", "content": "OpenAI creates AI products.", "score": 0.98}],
    }


def _newsapi_payload() -> dict:
    return {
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


def _fake_tavily_client(payload: dict | None = None, status_code: int = 200):
    payload = payload or {
        "answer": "OpenAI builds AI systems.",
        "results": [{"title": "OpenAI", "url": "https://openai.com/", "content": "OpenAI creates AI products.", "score": 0.98}],
    }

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


def _fake_newsapi_client(payload: dict | None = None, status_code: int = 200):
    payload = payload or {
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


def _bomb_client(message: str):
    class BombClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb) -> None:
            return None

        async def get(self, *args, **kwargs):
            raise AssertionError(message)

        async def post(self, *args, **kwargs):
            raise AssertionError(message)

    return BombClient
