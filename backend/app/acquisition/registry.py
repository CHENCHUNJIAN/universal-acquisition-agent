import json
from pathlib import Path

from app.acquisition.lifecycle import SEC_EDGAR_DEFAULT_EMAIL, refresh_lifecycle
from app.acquisition.schemas import ProviderConfig, RoutingRule
from app.core.config import migrate_legacy_config_file, settings
from app.core.security import mask_config


DEFAULT_ROUTING: dict[str, RoutingRule] = {
    "web_search": RoutingRule(default="tavily", fallback=["serpapi"]),
    "news_search": RoutingRule(default="newsapi", fallback=["tavily"]),
    "financial_data": RoutingRule(default="alpha_vantage", fallback=[]),
    "company_filings": RoutingRule(default="sec_edgar", fallback=[]),
    "web_crawl": RoutingRule(default="crawl4ai", fallback=["scrapling", "firecrawl"]),
    "structured_large_crawl": RoutingRule(default="scrapy", fallback=["crawl4ai"]),
    "adaptive_crawl": RoutingRule(default="scrapling", fallback=["firecrawl"]),
    "browser_task": RoutingRule(default="browser_use", fallback=["playwright"]),
    "custom_api_fetch": RoutingRule(default="custom_api", fallback=[]),
    "media_fetch": RoutingRule(default="youtube", fallback=["podcast"]),
    "document_fetch": RoutingRule(default="crawl4ai", fallback=["scrapling"]),
}


DEFAULT_PROVIDERS = [
    ProviderConfig(provider_id="tavily", name="Tavily", provider_type="search_api", priority=10, supported_task_types=["web_search", "news_search"], supported_intents=["collect_ai_news", "research_ai_company", "research_topic"], supported_capabilities=["acquire_news", "acquire_company", "research_topic"], reliability_level="B", cost_profile={"cost_per_request": 0.01, "currency": "USD"}, latency_profile={"avg_ms": 1200}, auth_required=True, auth_type="api_key", base_url="https://api.tavily.com/search", required_env_vars=["TAVILY_API_KEY"]),
    ProviderConfig(provider_id="serpapi", name="SerpAPI", provider_type="search_api", priority=20, supported_task_types=["web_search"], supported_intents=["research_topic", "research_ai_company"], supported_capabilities=["web_search"], reliability_level="B", cost_profile={"cost_per_request": 0.02, "currency": "USD"}, latency_profile={"avg_ms": 1500}, auth_required=True, auth_type="api_key", required_env_vars=["SERPAPI_API_KEY"]),
    ProviderConfig(provider_id="newsapi", name="NewsAPI", provider_type="data_api", priority=10, supported_task_types=["news_search"], supported_intents=["collect_ai_news", "monitor_ai_sources"], supported_capabilities=["acquire_news"], reliability_level="B", cost_profile={"cost_per_request": 0.005, "currency": "USD"}, latency_profile={"avg_ms": 900}, auth_required=True, auth_type="api_key", base_url="https://newsapi.org/v2/everything", required_env_vars=["NEWSAPI_API_KEY"]),
    ProviderConfig(provider_id="alpha_vantage", name="Alpha Vantage", provider_type="data_api", priority=10, supported_task_types=["financial_data"], supported_intents=["fetch_financial_data", "research_ai_investment", "research_ai_company"], supported_capabilities=["acquire_financial_data"], reliability_level="B", cost_profile={"cost_per_request": 0.01, "currency": "USD"}, latency_profile={"avg_ms": 1000}, auth_required=True, auth_type="api_key", base_url="https://www.alphavantage.co/query", required_env_vars=["ALPHA_VANTAGE_API_KEY"]),
    ProviderConfig(provider_id="sec_edgar", name="SEC EDGAR", provider_type="data_api", priority=10, supported_task_types=["company_filings"], supported_intents=["research_ai_company", "research_ai_investment"], supported_capabilities=["company_filings"], reliability_level="A", cost_profile={"cost_per_request": 0, "currency": "USD"}, latency_profile={"avg_ms": 1300}, base_url="https://data.sec.gov/submissions/CIK0000320193.json", headers={"User-Agent": f"UIAP/1.0 {SEC_EDGAR_DEFAULT_EMAIL}"}, metadata={"contact_email": SEC_EDGAR_DEFAULT_EMAIL}),
    ProviderConfig(provider_id="scrapy", name="Scrapy", provider_type="open_source_tool", priority=10, supported_task_types=["structured_large_crawl", "web_crawl"], supported_intents=["crawl_url", "research_topic"], supported_capabilities=["web_crawl", "structured_large_crawl"], reliability_level="C", cost_profile={"cost_per_request": 0, "currency": "USD"}, latency_profile={"avg_ms": 3500}, execution_type="python_module", install_command="pip install scrapy", run_command="python -m app.acquisition.providers.crawl.scrapy_runner"),
    ProviderConfig(provider_id="scrapling", name="Scrapling", provider_type="open_source_tool", priority=10, supported_task_types=["adaptive_crawl", "web_crawl"], supported_intents=["crawl_url", "research_topic"], supported_capabilities=["adaptive_crawl", "web_crawl"], reliability_level="C", cost_profile={"cost_per_request": 0, "currency": "USD"}, latency_profile={"avg_ms": 2500}, execution_type="python_module", install_command="pip install scrapling curl_cffi", run_command="python -m app.acquisition.providers.crawl.scrapling_runner"),
    ProviderConfig(provider_id="crawl4ai", name="Crawl4AI", provider_type="open_source_tool", priority=10, supported_task_types=["web_crawl", "structured_large_crawl", "document_fetch"], supported_intents=["crawl_url", "research_topic", "research_ai_company"], supported_capabilities=["web_crawl", "document_fetch"], reliability_level="C", cost_profile={"cost_per_request": 0, "currency": "USD"}, latency_profile={"avg_ms": 3000}, execution_type="python_module", install_command="pip install crawl4ai", run_command="python -m app.acquisition.providers.crawl.crawl4ai_runner"),
    ProviderConfig(provider_id="firecrawl", name="Firecrawl", provider_type="crawl_api", priority=20, supported_task_types=["web_crawl", "adaptive_crawl"], supported_intents=["crawl_url", "research_topic"], supported_capabilities=["web_crawl", "adaptive_crawl"], reliability_level="B", cost_profile={"cost_per_request": 0.02, "currency": "USD"}, latency_profile={"avg_ms": 2200}, auth_required=True, auth_type="bearer", base_url="https://api.firecrawl.dev/v1/scrape", required_env_vars=["FIRECRAWL_API_KEY"]),
    ProviderConfig(provider_id="browser_use", name="Browser Use", provider_type="browser", priority=10, supported_task_types=["browser_task"], supported_intents=["custom"], supported_capabilities=["browser_task"], reliability_level="C", latency_profile={"avg_ms": 5000}, execution_type="python_module", install_command="pip install browser-use", run_command="python -m app.acquisition.providers.browser.browser_use_runner"),
    ProviderConfig(provider_id="playwright", name="Playwright", provider_type="browser", priority=20, supported_task_types=["browser_task"], supported_intents=["custom"], supported_capabilities=["browser_task"], reliability_level="C", latency_profile={"avg_ms": 4000}, execution_type="python_module", install_command="pip install playwright", run_command="python -m app.acquisition.providers.browser.playwright_runner"),
    ProviderConfig(provider_id="custom_api", name="Custom API Provider", provider_type="custom_api", priority=50, supported_task_types=["custom_api_fetch"], supported_intents=["custom"], supported_capabilities=["custom_api_fetch"], reliability_level="C"),
    ProviderConfig(provider_id="custom_search", name="Custom Search Provider", provider_type="custom_search", priority=50, supported_task_types=["web_search"], supported_intents=["research_topic"], supported_capabilities=["web_search"], reliability_level="C"),
    ProviderConfig(provider_id="youtube", name="YouTube Provider", provider_type="media", priority=20, supported_task_types=["media_fetch"], supported_intents=["collect_media"], supported_capabilities=["media_fetch"], reliability_level="C"),
    ProviderConfig(provider_id="podcast", name="Podcast Provider", provider_type="media", priority=30, supported_task_types=["media_fetch"], supported_intents=["collect_media"], supported_capabilities=["media_fetch"], reliability_level="C"),
]


class ProviderRegistry:
    def __init__(self) -> None:
        config_dir = settings.storage_root / "config"
        config_dir.mkdir(parents=True, exist_ok=True)
        self.provider_path = config_dir / "providers.json"
        self.routing_path = config_dir / "routing.json"
        migrate_legacy_config_file("providers.json")
        migrate_legacy_config_file("routing.json")
        self._providers = self._load_providers()
        self._routing = self._load_routing()

    def list_providers(self, masked: bool = True) -> list[dict]:
        providers = [
            refresh_lifecycle(provider).model_dump()
            for provider in sorted(self._providers.values(), key=lambda item: item.priority)
        ]
        if masked:
            return [mask_config(provider) for provider in providers]
        return providers

    def get_provider(self, provider_id: str) -> ProviderConfig:
        if provider_id not in self._providers:
            raise KeyError(provider_id)
        return refresh_lifecycle(self._providers[provider_id])

    def upsert_provider(self, provider: ProviderConfig) -> ProviderConfig:
        self._providers[provider.provider_id] = refresh_lifecycle(provider)
        self._save_json(self.provider_path, [item.model_dump() for item in self._providers.values()])
        return self._providers[provider.provider_id]

    def delete_provider(self, provider_id: str) -> None:
        if provider_id not in self._providers:
            raise KeyError(provider_id)
        del self._providers[provider_id]
        self._save_json(self.provider_path, [item.model_dump() for item in self._providers.values()])

    def list_routing(self) -> dict[str, RoutingRule]:
        return self._routing

    def replace_routing(self, routing: dict[str, RoutingRule]) -> dict[str, RoutingRule]:
        self._routing = routing
        self._save_json(self.routing_path, {key: value.model_dump() for key, value in routing.items()})
        return self._routing

    def route(self, task_type: str, preferred: list[str], excluded: list[str], fallback_enabled: bool) -> list[ProviderConfig]:
        excluded_set = set(excluded)
        candidate_ids: list[str] = []
        candidate_ids.extend(preferred)
        rule = self._routing.get(task_type)
        if rule:
            if rule.default:
                candidate_ids.append(rule.default)
            if fallback_enabled:
                candidate_ids.extend(rule.fallback)
        candidate_ids.extend(
            provider.provider_id
            for provider in sorted(self._providers.values(), key=lambda item: item.priority)
            if task_type in provider.supported_task_types and not provider.fake_mode and provider.provider_type != "fake"
        )
        seen = set()
        providers: list[ProviderConfig] = []
        for provider_id in candidate_ids:
            if provider_id in seen or provider_id in excluded_set:
                continue
            seen.add(provider_id)
            provider = self._providers.get(provider_id)
            if provider and provider.enabled and not provider.fake_mode and provider.provider_type != "fake" and task_type in provider.supported_task_types:
                providers.append(refresh_lifecycle(provider))
        return providers

    def _load_providers(self) -> dict[str, ProviderConfig]:
        if self.provider_path.exists():
            data = json.loads(self.provider_path.read_text(encoding="utf-8"))
            providers = [self._merge_default(ProviderConfig(**item)) for item in data]
        else:
            providers = DEFAULT_PROVIDERS
            self._save_json(self.provider_path, [item.model_dump() for item in providers])
        return {provider.provider_id: refresh_lifecycle(provider) for provider in providers}

    def _merge_default(self, provider: ProviderConfig) -> ProviderConfig:
        defaults = {item.provider_id: item for item in DEFAULT_PROVIDERS}
        default = defaults.get(provider.provider_id)
        if default:
            provider.required_env_vars = provider.required_env_vars or default.required_env_vars
            provider.supported_task_types = provider.supported_task_types or default.supported_task_types
            provider.supported_intents = provider.supported_intents or default.supported_intents
            provider.supported_capabilities = provider.supported_capabilities or default.supported_capabilities
            provider.provider_type = provider.provider_type or default.provider_type
            if provider.auth_type == "none" and default.auth_type != "none":
                provider.auth_type = default.auth_type
            provider.reliability_level = default.reliability_level
            provider.cost_profile = provider.cost_profile or default.cost_profile
            provider.latency_profile = provider.latency_profile or default.latency_profile
            provider.auth_required = default.auth_required
            provider.quota_config = provider.quota_config or default.quota_config
            provider.health_check_config = provider.health_check_config or default.health_check_config
            provider.base_url = provider.base_url or default.base_url
            provider.headers = provider.headers or default.headers
            provider.method = provider.method or default.method
            provider.metadata = provider.metadata or default.metadata
            provider.install_command = provider.install_command or default.install_command
            provider.run_command = provider.run_command or default.run_command
            provider.execution_type = provider.execution_type or default.execution_type
        if provider.provider_id == "sec_edgar":
            contact_email = str(provider.metadata.get("contact_email") or "").replace("@gmain.com", "@gmail.com")
            if contact_email:
                provider.metadata["contact_email"] = contact_email
            user_agent = provider.headers.get("User-Agent", "")
            if "@gmain.com" in user_agent:
                provider.headers["User-Agent"] = user_agent.replace("@gmain.com", "@gmail.com")
        provider.fake_mode = False
        return provider

    def _load_routing(self) -> dict[str, RoutingRule]:
        if self.routing_path.exists():
            data = json.loads(self.routing_path.read_text(encoding="utf-8"))
            return {key: RoutingRule(**value) for key, value in data.items()}
        self._save_json(self.routing_path, {key: value.model_dump() for key, value in DEFAULT_ROUTING.items()})
        return DEFAULT_ROUTING.copy()

    def _save_json(self, path: Path, payload) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


registry = ProviderRegistry()
