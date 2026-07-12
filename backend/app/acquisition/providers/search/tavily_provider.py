import os
from time import perf_counter
from typing import Any

import httpx

from app.acquisition.providers.common import RealSearchProvider
from app.acquisition.providers.common import ProviderUnavailableError, stable_id
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderTestResult, utc_now


TAVILY_VALIDATION_ENDPOINT = "https://api.tavily.com/search"
TAVILY_VALIDATION_QUERY = "OpenAI"


class TavilyProvider(RealSearchProvider):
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
                message="Tavily API key is required.",
                latency_ms=self._latency(start),
                api_key_configured=False,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url,
                validation_endpoint=TAVILY_VALIDATION_ENDPOINT,
                suggested_fix="Configure TAVILY_API_KEY in Provider settings or .env.",
                diagnostics={
                    **diagnostics,
                    "suggested_fix": "Configure TAVILY_API_KEY in Provider settings or .env.",
                },
            )

        payload = {"query": TAVILY_VALIDATION_QUERY, "max_results": 1, "search_depth": "basic"}
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.post(TAVILY_VALIDATION_ENDPOINT, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            latency = self._latency(start)
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message="Tavily validation request failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url,
                validation_endpoint=TAVILY_VALIDATION_ENDPOINT,
                stderr=str(exc),
                suggested_fix="Check network connectivity and Tavily API endpoint.",
                diagnostics={
                    **diagnostics,
                    "latency_ms": latency,
                    "error": str(exc),
                    "suggested_fix": "Check network connectivity and Tavily API endpoint.",
                },
            )

        latency = self._latency(start)
        excerpt = self._safe_excerpt(response.text)
        result_count = self._result_count(response)
        common = {
            **diagnostics,
            "http_status": response.status_code,
            "response_excerpt": excerpt,
            "latency_ms": latency,
            "result_count": result_count,
            "validation_query": TAVILY_VALIDATION_QUERY,
        }
        if response.status_code in {401, 403}:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="AUTHENTICATION_FAILED",
                message="Tavily authentication failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url,
                validation_endpoint=TAVILY_VALIDATION_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check whether TAVILY_API_KEY is valid.",
                diagnostics={**common, "suggested_fix": "Check whether TAVILY_API_KEY is valid."},
            )
        if response.status_code == 429:
            return self._quota_result("RATE_LIMITED", "Tavily rate limit was reached.", latency, response.status_code, excerpt, common)
        if response.status_code in {402, 409} or "quota" in response.text.lower():
            return self._quota_result("QUOTA_EXCEEDED", "Tavily quota appears to be exceeded.", latency, response.status_code, excerpt, common)
        if response.status_code >= 400:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message="Tavily validation failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url,
                validation_endpoint=TAVILY_VALIDATION_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check network connectivity and Tavily API endpoint.",
                diagnostics={**common, "suggested_fix": "Check network connectivity and Tavily API endpoint."},
            )
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=True,
            status="READY",
            message="Tavily validation succeeded.",
            latency_ms=latency,
            api_key_configured=True,
            auth_type=self.config.auth_type,
            base_url=self.config.base_url,
            validation_endpoint=TAVILY_VALIDATION_ENDPOINT,
            http_status=response.status_code,
            response_excerpt=excerpt,
            diagnostics=common,
        )

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        api_key = self._api_key()
        if not api_key:
            raise ProviderUnavailableError(
                "Tavily API key is required for execution.",
                diagnostics={
                    "provider_id": self.config.provider_id,
                    "task_type": request.task_type,
                    "api_key_configured": False,
                    "validation_endpoint": TAVILY_VALIDATION_ENDPOINT,
                    "suggested_fix": "Configure TAVILY_API_KEY in Provider settings or .env.",
                },
                status="setup_required",
            )
        query = request.query or " ".join(request.keywords)
        if not query:
            raise ProviderUnavailableError("Tavily execution requires a query or keywords.")
        payload = {
            "query": query,
            "max_results": max(1, min(request.max_results, 20)),
            "search_depth": request.metadata.get("search_depth", "basic"),
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.post(TAVILY_VALIDATION_ENDPOINT, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            message = str(exc) or repr(exc)
            raise ProviderUnavailableError(
                f"Tavily execution request failed: {message}",
                diagnostics={
                    **self._execution_diagnostics(request, query, payload),
                    "exception_type": type(exc).__name__,
                    "exception_repr": repr(exc),
                    "exception_message": message,
                    "suggested_fix": "Check network connectivity, Tavily API endpoint, and proxy/firewall settings.",
                },
                status="error_unknown",
            ) from exc
        if response.status_code >= 400:
            excerpt = self._safe_excerpt(response.text)
            suggested_fix = "Check Tavily request parameters and service availability."
            if response.status_code in {401, 403}:
                suggested_fix = "Check whether TAVILY_API_KEY is valid and authorized."
            elif response.status_code == 429:
                suggested_fix = "Check Tavily quota or wait for rate limit reset."
            elif response.status_code in {402, 409} or "quota" in response.text.lower():
                suggested_fix = "Check Tavily billing/quota settings."
            raise ProviderUnavailableError(
                f"Tavily execution failed with HTTP {response.status_code}: {excerpt or 'No response body returned.'}",
                diagnostics={
                    **self._execution_diagnostics(request, query, payload),
                    "http_status": response.status_code,
                    "response_excerpt": excerpt,
                    "suggested_fix": suggested_fix,
                },
                status="setup_required" if response.status_code in {401, 403, 429, 402, 409} else "failed",
            )
        try:
            data = response.json()
        except ValueError as exc:
            raise ProviderUnavailableError(
                "Tavily execution returned invalid JSON.",
                diagnostics={
                    **self._execution_diagnostics(request, query, payload),
                    "http_status": response.status_code,
                    "response_excerpt": self._safe_excerpt(response.text),
                    "exception_type": type(exc).__name__,
                    "exception_repr": repr(exc),
                    "exception_message": str(exc) or repr(exc),
                    "suggested_fix": "Inspect Tavily response body and confirm the API contract has not changed.",
                },
            ) from exc
        results = data.get("results", [])
        if not isinstance(results, list):
            raise ProviderUnavailableError(
                "Tavily execution response did not contain a results list.",
                diagnostics={
                    **self._execution_diagnostics(request, query, payload),
                    "http_status": response.status_code,
                    "response_excerpt": self._safe_excerpt(response.text),
                    "suggested_fix": "Inspect Tavily response mapping; expected a top-level 'results' list.",
                },
            )
        items: list[AcquisitionItem] = []
        for index, result in enumerate(results[: request.max_results], start=1):
            if not isinstance(result, dict):
                continue
            url = result.get("url") or result.get("link")
            title = result.get("title") or url or f"Tavily result {index}"
            content = result.get("content") or result.get("raw_content") or result.get("snippet") or ""
            score = result.get("score")
            markdown = f"# {title}\n\n{content}\n\nSource: {url or 'unavailable'}"
            items.append(
                AcquisitionItem(
                    item_id=stable_id(self.config.provider_id, f"{query}:{url or title}:{index}"),
                    title=title,
                    url=url,
                    original_url=url,
                    source_name=self.config.name,
                    source_type="search",
                    content=content,
                    markdown=markdown,
                    summary=content[:500] if content else None,
                    raw_json=result,
                    retrieved_at=utc_now(),
                    language=request.language,
                    credibility_score=float(score) if isinstance(score, (int, float)) else None,
                    metadata={
                        "provider_id": self.config.provider_id,
                        "real_provider": True,
                        "query": query,
                        "answer": data.get("answer"),
                    },
                )
            )
        return items

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    def metadata(self) -> dict:
        return {
            **super().metadata(),
            "validation_endpoint": TAVILY_VALIDATION_ENDPOINT,
            "execution_endpoint": TAVILY_VALIDATION_ENDPOINT,
        }

    def _api_key(self) -> str | None:
        return (
            self.config.environment.get("TAVILY_API_KEY")
            or os.getenv("TAVILY_API_KEY")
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
            "base_url": self.config.base_url,
            "validation_endpoint": TAVILY_VALIDATION_ENDPOINT,
            "quota_status": self.config.quota_config or self.config.quota or self.config.quota_info,
        }

    def _execution_diagnostics(self, request: AcquisitionRequest, query: str, payload: dict[str, Any]) -> dict[str, Any]:
        return {
            "provider_id": self.config.provider_id,
            "task_type": request.task_type,
            "request_url": TAVILY_VALIDATION_ENDPOINT,
            "validation_endpoint": TAVILY_VALIDATION_ENDPOINT,
            "query": query,
            "max_results": payload["max_results"],
            "search_depth": payload["search_depth"],
            "request_summary": {
                "task_type": request.task_type,
                "has_query": bool(request.query),
                "keyword_count": len(request.keywords),
                "url_count": len(request.urls),
                "max_results": request.max_results,
                "language": request.language,
                "intent": request.metadata.get("intent"),
            },
        }

    def _quota_result(self, status: str, message: str, latency: int, http_status: int, excerpt: str, diagnostics: dict[str, Any]) -> ProviderTestResult:
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=False,
            status=status,
            message=message,
            latency_ms=latency,
            api_key_configured=True,
            auth_type=self.config.auth_type,
            base_url=self.config.base_url,
            validation_endpoint=TAVILY_VALIDATION_ENDPOINT,
            http_status=http_status,
            response_excerpt=excerpt,
            quota_status=self.config.quota_config or self.config.quota or self.config.quota_info,
            suggested_fix="Check Tavily quota or wait for rate limit reset.",
            diagnostics={**diagnostics, "suggested_fix": "Check Tavily quota or wait for rate limit reset."},
        )

    def _latency(self, start: float) -> int:
        return int((perf_counter() - start) * 1000)

    def _safe_excerpt(self, text: str) -> str:
        api_key = os.getenv("TAVILY_API_KEY")
        if api_key:
            text = text.replace(api_key, "[masked]")
        return text[:800]

    def _result_count(self, response: httpx.Response) -> int:
        try:
            payload = response.json()
        except ValueError:
            return 0
        results = payload.get("results", [])
        return len(results) if isinstance(results, list) else 0
