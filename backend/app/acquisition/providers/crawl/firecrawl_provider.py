from time import perf_counter
from typing import Any

import httpx

from app.acquisition.providers.common import ProviderUnavailableError, RealCrawlProvider, env_value, stable_id
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderTestResult, utc_now


FIRECRAWL_SCRAPE_ENDPOINT = "https://api.firecrawl.dev/v1/scrape"
FIRECRAWL_VALIDATION_URL = "https://example.com"


class FirecrawlProvider(RealCrawlProvider):
    source_type = "webpage"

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
                message="Firecrawl API key is required.",
                latency_ms=self._latency(start),
                api_key_configured=False,
                auth_type=self.config.auth_type or "bearer",
                base_url=self._endpoint(),
                validation_endpoint=self._endpoint(),
                suggested_fix="Configure FIRECRAWL_API_KEY in Provider settings or .env.",
                diagnostics={**diagnostics, "suggested_fix": "Configure FIRECRAWL_API_KEY in Provider settings or .env."},
            )
        payload = {"url": FIRECRAWL_VALIDATION_URL, "formats": ["markdown"], "onlyMainContent": True}
        return await self._request_validation(payload, start, diagnostics, api_key)

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        api_key = self._api_key()
        if not api_key:
            raise ProviderUnavailableError(
                "Firecrawl API key is required for execution.",
                diagnostics={
                    **self._base_diagnostics(api_key_configured=False),
                    "provider_id": self.config.provider_id,
                    "task_type": request.task_type,
                    "suggested_fix": "Configure FIRECRAWL_API_KEY in Provider settings or .env.",
                },
                status="setup_required",
            )
        url = self._target_url(request)
        if not url:
            raise ProviderUnavailableError(
                "Firecrawl execution requires a URL.",
                diagnostics={
                    **self._base_diagnostics(api_key_configured=True),
                    "provider_id": self.config.provider_id,
                    "task_type": request.task_type,
                    "suggested_fix": "Provide urls: ['https://example.com'] or target as a URL.",
                },
                status="setup_required",
            )
        payload = {"url": url, "formats": ["markdown", "html"], "onlyMainContent": True}
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.post(self._endpoint(), json=payload, headers=self._headers(api_key))
        except httpx.HTTPError as exc:
            message = str(exc) or repr(exc)
            raise ProviderUnavailableError(
                f"Firecrawl execution request failed: {message}",
                diagnostics={
                    **self._execution_diagnostics(request, url),
                    "exception_type": type(exc).__name__,
                    "exception_repr": repr(exc),
                    "exception_message": message,
                    "suggested_fix": "Check network connectivity and Firecrawl API endpoint.",
                },
                status="error_unknown",
            ) from exc
        if response.status_code >= 400:
            excerpt = self._safe_excerpt(response.text)
            suggested_fix = "Check Firecrawl request parameters and service availability."
            failure_status = "failed"
            if response.status_code in {401, 403}:
                suggested_fix = "Check whether FIRECRAWL_API_KEY is valid."
                failure_status = "setup_required"
            elif response.status_code == 429:
                suggested_fix = "Check Firecrawl quota or wait for rate limit reset."
                failure_status = "setup_required"
            raise ProviderUnavailableError(
                f"Firecrawl execution failed with HTTP {response.status_code}: {excerpt or 'No response body returned.'}",
                diagnostics={
                    **self._execution_diagnostics(request, url),
                    "http_status": response.status_code,
                    "response_excerpt": excerpt,
                    "suggested_fix": suggested_fix,
                },
                status=failure_status,
            )
        payload = self._safe_json(response)
        data = self._extract_data(payload)
        if not data:
            raise ProviderUnavailableError(
                "Firecrawl execution response did not contain scrape data.",
                diagnostics={
                    **self._execution_diagnostics(request, url),
                    "http_status": response.status_code,
                    "response_excerpt": self._safe_excerpt(response.text),
                    "suggested_fix": "Inspect Firecrawl response mapping; expected data, markdown, html, or metadata.",
                },
            )
        return [self._item_from_data(data, payload, url, response.status_code, self._safe_excerpt(response.text), request)]

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    def metadata(self) -> dict:
        return {
            **super().metadata(),
            "validation_endpoint": self._endpoint(),
            "execution_endpoint": self._endpoint(),
            "scoped_capability": "single_url_scrape",
        }

    async def _request_validation(
        self,
        payload: dict[str, Any],
        start: float,
        diagnostics: dict[str, Any],
        api_key: str,
    ) -> ProviderTestResult:
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.post(self._endpoint(), json=payload, headers=self._headers(api_key))
        except httpx.HTTPError as exc:
            latency = self._latency(start)
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message="Firecrawl validation request failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type or "bearer",
                base_url=self._endpoint(),
                validation_endpoint=self._endpoint(),
                stderr=str(exc),
                suggested_fix="Check network connectivity and Firecrawl API endpoint.",
                diagnostics={**diagnostics, "latency_ms": latency, "error": str(exc), "suggested_fix": "Check network connectivity and Firecrawl API endpoint."},
            )

        latency = self._latency(start)
        payload_json = self._safe_json(response)
        excerpt = self._safe_excerpt(response.text)
        data = self._extract_data(payload_json)
        common = {
            **diagnostics,
            "http_status": response.status_code,
            "response_excerpt": excerpt,
            "latency_ms": latency,
            "result_count": 1 if data else 0,
            "validation_url": FIRECRAWL_VALIDATION_URL,
        }
        if response.status_code in {401, 403}:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="AUTHENTICATION_FAILED",
                message="Firecrawl authentication failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type or "bearer",
                base_url=self._endpoint(),
                validation_endpoint=self._endpoint(),
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check whether FIRECRAWL_API_KEY is valid.",
                diagnostics={**common, "suggested_fix": "Check whether FIRECRAWL_API_KEY is valid."},
            )
        if response.status_code == 429:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="RATE_LIMITED",
                message="Firecrawl rate limit was reached.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type or "bearer",
                base_url=self._endpoint(),
                validation_endpoint=self._endpoint(),
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check Firecrawl quota or wait for rate limit reset.",
                diagnostics={**common, "suggested_fix": "Check Firecrawl quota or wait for rate limit reset."},
            )
        if response.status_code >= 400 or payload_json.get("success") is False:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message=str(payload_json.get("error") or "Firecrawl validation failed."),
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type or "bearer",
                base_url=self._endpoint(),
                validation_endpoint=self._endpoint(),
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check Firecrawl request parameters and endpoint availability.",
                diagnostics={**common, "suggested_fix": "Check Firecrawl request parameters and endpoint availability."},
            )
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=True,
            status="READY",
            message="Firecrawl validation succeeded.",
            latency_ms=latency,
            api_key_configured=True,
            auth_type=self.config.auth_type or "bearer",
            base_url=self._endpoint(),
            validation_endpoint=self._endpoint(),
            http_status=response.status_code,
            response_excerpt=excerpt,
            diagnostics=common,
        )

    def _api_key(self) -> str | None:
        return (
            self.config.environment.get("FIRECRAWL_API_KEY")
            or env_value("FIRECRAWL_API_KEY")
            or self.config.headers.get("X-Api-Key")
            or self.config.headers.get("x-api-key")
            or self._bearer_from_headers()
        )

    def _bearer_from_headers(self) -> str | None:
        authorization = self.config.headers.get("Authorization") or self.config.headers.get("authorization")
        if authorization and authorization.lower().startswith("bearer "):
            return authorization.split(" ", 1)[1].strip()
        return None

    def _headers(self, api_key: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    def _endpoint(self) -> str:
        return self.config.base_url or FIRECRAWL_SCRAPE_ENDPOINT

    def _base_diagnostics(self, api_key_configured: bool) -> dict[str, Any]:
        return {
            "api_key_configured": api_key_configured,
            "auth_type": self.config.auth_type or "bearer",
            "base_url": self._endpoint(),
            "validation_endpoint": self._endpoint(),
            "quota_status": self.config.quota_config or self.config.quota or self.config.quota_info,
            "scoped_capability": "single_url_scrape",
        }

    def _execution_diagnostics(self, request: AcquisitionRequest, url: str) -> dict[str, Any]:
        return {
            "provider_id": self.config.provider_id,
            "task_type": request.task_type,
            "request_url": self._endpoint(),
            "validation_endpoint": self._endpoint(),
            "target_url": url,
            "api_key_configured": bool(self._api_key()),
            "auth_type": self.config.auth_type or "bearer",
            "base_url": self._endpoint(),
            "scoped_capability": "single_url_scrape",
            "request_summary": {
                "task_type": request.task_type,
                "has_query": bool(request.query),
                "url_count": len(request.urls),
                "max_results": request.max_results,
                "language": request.language,
                "intent": request.metadata.get("intent"),
            },
        }

    def _target_url(self, request: AcquisitionRequest) -> str | None:
        if request.urls:
            return request.urls[0]
        if request.query and request.query.startswith(("http://", "https://")):
            return request.query
        return None

    def _extract_data(self, payload: dict[str, Any]) -> dict[str, Any]:
        data = payload.get("data")
        if isinstance(data, dict):
            return data
        if any(key in payload for key in ("markdown", "html", "metadata", "content")):
            return payload
        return {}

    def _item_from_data(
        self,
        data: dict[str, Any],
        raw_payload: dict[str, Any],
        url: str,
        http_status: int,
        response_excerpt: str,
        request: AcquisitionRequest,
    ) -> AcquisitionItem:
        metadata = data.get("metadata") if isinstance(data.get("metadata"), dict) else {}
        title = metadata.get("title") or data.get("title") or url
        markdown = data.get("markdown") or data.get("content") or ""
        html = data.get("html") or data.get("rawHtml")
        content = data.get("content") or markdown or self._plain_text_from_html(html)
        final_url = metadata.get("sourceURL") or metadata.get("url") or data.get("url") or url
        return AcquisitionItem(
            item_id=stable_id(self.config.provider_id, f"{url}:{title}"),
            title=title,
            url=final_url,
            original_url=url,
            source_name=self.config.name,
            source_type=self.source_type,
            content=content,
            markdown=markdown,
            html=html,
            summary=(content or markdown or "")[:500] or None,
            raw_json=raw_payload,
            retrieved_at=utc_now(),
            language=request.language,
            citation={"url": final_url, "retrieved_at": utc_now(), "provider": self.config.provider_id},
            metadata={
                "provider_id": self.config.provider_id,
                "real_provider": True,
                "api_key_configured": bool(self._api_key()),
                "http_status": http_status,
                "response_excerpt": response_excerpt,
                "scoped_capability": "single_url_scrape",
            },
        )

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

    def _plain_text_from_html(self, html: str | None) -> str | None:
        if not html:
            return None
        return html.replace("<", " <").replace(">", "> ").strip()[:4000]

    def _latency(self, start: float) -> int:
        return int((perf_counter() - start) * 1000)
