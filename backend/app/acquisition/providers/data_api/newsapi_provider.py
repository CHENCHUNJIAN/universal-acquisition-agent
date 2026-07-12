from time import perf_counter
from typing import Any

import httpx

from app.acquisition.providers.common import ProviderUnavailableError, RealSearchProvider, env_value, stable_id
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderTestResult, utc_now


NEWSAPI_ENDPOINT = "https://newsapi.org/v2/everything"
NEWSAPI_VALIDATION_QUERY = "OpenAI"


class NewsApiProvider(RealSearchProvider):
    source_type = "news"

    async def validate(self) -> ProviderTestResult:
        return await self.test()

    async def test(self) -> ProviderTestResult:
        start = perf_counter()
        api_key = self._api_key()
        diagnostics = self._base_diagnostics(api_key_configured=bool(api_key))
        if not api_key:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="API_KEY_REQUIRED",
                message="NewsAPI key is required.",
                latency_ms=self._latency(start),
                api_key_configured=False,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or NEWSAPI_ENDPOINT,
                validation_endpoint=NEWSAPI_ENDPOINT,
                suggested_fix="Configure NEWSAPI_API_KEY.",
                diagnostics={**diagnostics, "suggested_fix": "Configure NEWSAPI_API_KEY."},
            )

        params = {
            "q": NEWSAPI_VALIDATION_QUERY,
            "pageSize": 1,
            "sortBy": "publishedAt",
            "apiKey": api_key,
        }
        response = await self._request(params, start, diagnostics)
        return response

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        api_key = self._api_key()
        if not api_key:
            raise ProviderUnavailableError("NewsAPI key is required for execution.")
        query = request.query or " ".join(request.keywords)
        if not query:
            raise ProviderUnavailableError("NewsAPI execution requires a query or keywords.")
        params: dict[str, Any] = {
            "q": query,
            "pageSize": max(1, min(request.max_results, 100)),
            "sortBy": "publishedAt",
            "apiKey": api_key,
        }
        if request.language:
            params["language"] = request.language
        if request.date_from:
            params["from"] = request.date_from
        if request.date_to:
            params["to"] = request.date_to
        if request.domains:
            params["domains"] = ",".join(request.domains)

        async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
            response = await client.get(NEWSAPI_ENDPOINT, params=params)
        payload = self._parse_execution_payload(response)
        articles = payload.get("articles", [])
        items: list[AcquisitionItem] = []
        for index, article in enumerate(articles[: request.max_results], start=1):
            if not isinstance(article, dict):
                continue
            url = article.get("url")
            title = article.get("title") or url or f"NewsAPI article {index}"
            description = article.get("description") or ""
            content = article.get("content") or description
            source = article.get("source") if isinstance(article.get("source"), dict) else {}
            source_name = source.get("name") or self.config.name
            markdown = f"# {title}\n\n{content}\n\nSource: {url or 'unavailable'}"
            items.append(
                AcquisitionItem(
                    item_id=stable_id(self.config.provider_id, f"{query}:{url or title}:{index}"),
                    title=title,
                    url=url,
                    original_url=url,
                    source_name=source_name,
                    source_type=self.source_type,
                    content=content,
                    markdown=markdown,
                    summary=description or (content[:500] if content else None),
                    raw_json=article,
                    published_at=article.get("publishedAt"),
                    retrieved_at=utc_now(),
                    author=article.get("author"),
                    language=request.language,
                    metadata={
                        "provider_id": self.config.provider_id,
                        "real_provider": True,
                        "query": query,
                        "source_id": source.get("id"),
                    },
                )
            )
        return items

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    def metadata(self) -> dict:
        return {
            **super().metadata(),
            "validation_endpoint": NEWSAPI_ENDPOINT,
            "execution_endpoint": NEWSAPI_ENDPOINT,
        }

    async def _request(self, params: dict[str, Any], start: float, diagnostics: dict[str, Any]) -> ProviderTestResult:
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.get(NEWSAPI_ENDPOINT, params=params)
        except httpx.HTTPError as exc:
            latency = self._latency(start)
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message="NewsAPI validation request failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or NEWSAPI_ENDPOINT,
                validation_endpoint=NEWSAPI_ENDPOINT,
                stderr=str(exc),
                suggested_fix="Check network connectivity and NewsAPI endpoint.",
                diagnostics={**diagnostics, "latency_ms": latency, "error": str(exc), "suggested_fix": "Check network connectivity and NewsAPI endpoint."},
            )
        latency = self._latency(start)
        payload = self._safe_json(response)
        excerpt = self._safe_excerpt(response.text)
        code = payload.get("code")
        result_count = len(payload.get("articles", [])) if isinstance(payload.get("articles"), list) else 0
        common = {
            **diagnostics,
            "http_status": response.status_code,
            "response_excerpt": excerpt,
            "latency_ms": latency,
            "result_count": result_count,
            "validation_query": NEWSAPI_VALIDATION_QUERY,
        }
        if response.status_code in {401, 403} or code in {"apiKeyInvalid", "apiKeyDisabled"}:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="AUTHENTICATION_FAILED",
                message="NewsAPI authentication failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or NEWSAPI_ENDPOINT,
                validation_endpoint=NEWSAPI_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check whether NEWSAPI_API_KEY is valid.",
                diagnostics={**common, "suggested_fix": "Check whether NEWSAPI_API_KEY is valid."},
            )
        if response.status_code == 429 or code == "rateLimited":
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="RATE_LIMITED",
                message="NewsAPI rate limit was reached.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or NEWSAPI_ENDPOINT,
                validation_endpoint=NEWSAPI_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check NewsAPI quota or wait for rate limit reset.",
                diagnostics={**common, "suggested_fix": "Check NewsAPI quota or wait for rate limit reset."},
            )
        if code == "maximumResultsReached":
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="QUOTA_EXCEEDED",
                message="NewsAPI quota appears to be exceeded.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or NEWSAPI_ENDPOINT,
                validation_endpoint=NEWSAPI_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check NewsAPI quota or upgrade the plan.",
                diagnostics={**common, "suggested_fix": "Check NewsAPI quota or upgrade the plan."},
            )
        if response.status_code >= 400 or payload.get("status") == "error":
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message=str(payload.get("message") or "NewsAPI validation failed."),
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or NEWSAPI_ENDPOINT,
                validation_endpoint=NEWSAPI_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check NewsAPI request parameters and endpoint availability.",
                diagnostics={**common, "suggested_fix": "Check NewsAPI request parameters and endpoint availability."},
            )
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=True,
            status="READY",
            message="NewsAPI validation succeeded.",
            latency_ms=latency,
            api_key_configured=True,
            auth_type=self.config.auth_type,
            base_url=self.config.base_url or NEWSAPI_ENDPOINT,
            validation_endpoint=NEWSAPI_ENDPOINT,
            http_status=response.status_code,
            response_excerpt=excerpt,
            diagnostics=common,
        )

    def _parse_execution_payload(self, response: httpx.Response) -> dict[str, Any]:
        payload = self._safe_json(response)
        excerpt = self._safe_excerpt(response.text)
        code = payload.get("code")
        if response.status_code in {401, 403} or code in {"apiKeyInvalid", "apiKeyDisabled"}:
            raise ProviderUnavailableError(f"NewsAPI authentication failed: {excerpt}")
        if response.status_code == 429 or code == "rateLimited":
            raise ProviderUnavailableError("NewsAPI rate limit was reached. Check NewsAPI quota or wait for rate limit reset.")
        if code == "maximumResultsReached":
            raise ProviderUnavailableError("NewsAPI quota appears to be exceeded. Check NewsAPI quota or upgrade the plan.")
        if response.status_code >= 400 or payload.get("status") == "error":
            raise ProviderUnavailableError(str(payload.get("message") or f"NewsAPI execution failed with HTTP {response.status_code}."))
        articles = payload.get("articles", [])
        if not isinstance(articles, list):
            raise ProviderUnavailableError("NewsAPI execution response did not contain an articles list.")
        return payload

    def _api_key(self) -> str | None:
        return (
            self.config.environment.get("NEWSAPI_API_KEY")
            or env_value("NEWSAPI_API_KEY")
            or self.config.headers.get("X-Api-Key")
            or self.config.headers.get("x-api-key")
            or self._bearer_from_headers()
        )

    def _bearer_from_headers(self) -> str | None:
        authorization = self.config.headers.get("Authorization") or self.config.headers.get("authorization")
        if authorization and authorization.lower().startswith("bearer "):
            return authorization.split(" ", 1)[1].strip()
        return None

    def _base_diagnostics(self, api_key_configured: bool) -> dict[str, Any]:
        return {
            "api_key_configured": api_key_configured,
            "auth_type": self.config.auth_type,
            "base_url": self.config.base_url or NEWSAPI_ENDPOINT,
            "validation_endpoint": NEWSAPI_ENDPOINT,
            "quota_status": self.config.quota_config or self.config.quota or self.config.quota_info,
        }

    def _safe_json(self, response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json()
        except ValueError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def _safe_excerpt(self, text: str) -> str:
        api_key = self._api_key()
        if api_key:
            text = text.replace(api_key, "[masked]")
        return text[:800]

    def _latency(self, start: float) -> int:
        return int((perf_counter() - start) * 1000)
