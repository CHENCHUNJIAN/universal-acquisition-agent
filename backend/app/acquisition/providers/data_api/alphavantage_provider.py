import re
from time import perf_counter
from urllib.parse import urlencode

import httpx

from app.acquisition.providers.common import ProviderUnavailableError, RealDataProvider, env_value, stable_id
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderTestResult, utc_now


ALPHA_VANTAGE_ENDPOINT = "https://www.alphavantage.co/query"
ALPHA_VANTAGE_VALIDATION_SYMBOL = "IBM"
TICKER_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9.\-]{0,9}$")


class AlphaVantageProvider(RealDataProvider):
    source_type = "financial_data"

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
                message="Alpha Vantage API key is required.",
                latency_ms=self._latency(start),
                api_key_configured=False,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or ALPHA_VANTAGE_ENDPOINT,
                validation_endpoint=ALPHA_VANTAGE_ENDPOINT,
                suggested_fix="Configure ALPHAVANTAGE_API_KEY.",
                diagnostics={**diagnostics, "suggested_fix": "Configure ALPHAVANTAGE_API_KEY."},
            )

        params = {
            "function": "GLOBAL_QUOTE",
            "symbol": ALPHA_VANTAGE_VALIDATION_SYMBOL,
            "apikey": api_key,
        }
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.get(ALPHA_VANTAGE_ENDPOINT, params=params)
        except httpx.HTTPError as exc:
            latency = self._latency(start)
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message="Alpha Vantage validation request failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or ALPHA_VANTAGE_ENDPOINT,
                validation_endpoint=ALPHA_VANTAGE_ENDPOINT,
                stderr=str(exc),
                suggested_fix="Check network connectivity and Alpha Vantage endpoint.",
                diagnostics={**diagnostics, "latency_ms": latency, "error": str(exc), "suggested_fix": "Check network connectivity and Alpha Vantage endpoint."},
            )

        latency = self._latency(start)
        payload = self._safe_json(response)
        excerpt = self._safe_excerpt(response.text)
        quote = payload.get("Global Quote")
        common = {
            **diagnostics,
            "http_status": response.status_code,
            "response_excerpt": excerpt,
            "latency_ms": latency,
            "result_count": 1 if isinstance(quote, dict) and quote else 0,
            "validation_symbol": ALPHA_VANTAGE_VALIDATION_SYMBOL,
        }
        note = str(payload.get("Note") or "")
        error_message = str(payload.get("Error Message") or "")
        information = str(payload.get("Information") or "")
        if response.status_code in {401, 403}:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="AUTHENTICATION_FAILED",
                message="Alpha Vantage authentication failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or ALPHA_VANTAGE_ENDPOINT,
                validation_endpoint=ALPHA_VANTAGE_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check whether ALPHAVANTAGE_API_KEY is valid.",
                diagnostics={**common, "suggested_fix": "Check whether ALPHAVANTAGE_API_KEY is valid."},
            )
        if note:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="RATE_LIMITED",
                message="Alpha Vantage rate limit reached.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or ALPHA_VANTAGE_ENDPOINT,
                validation_endpoint=ALPHA_VANTAGE_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Alpha Vantage rate limit reached.",
                diagnostics={**common, "suggested_fix": "Alpha Vantage rate limit reached."},
            )
        if error_message or information:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message=error_message or information or "Alpha Vantage validation failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or ALPHA_VANTAGE_ENDPOINT,
                validation_endpoint=ALPHA_VANTAGE_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check Alpha Vantage request parameters and account status.",
                diagnostics={**common, "suggested_fix": "Check Alpha Vantage request parameters and account status."},
            )
        if response.status_code >= 400 or not isinstance(quote, dict) or not quote:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message="Alpha Vantage validation failed.",
                latency_ms=latency,
                api_key_configured=True,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or ALPHA_VANTAGE_ENDPOINT,
                validation_endpoint=ALPHA_VANTAGE_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check Alpha Vantage endpoint response.",
                diagnostics={**common, "suggested_fix": "Check Alpha Vantage endpoint response."},
            )
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=True,
            status="READY",
            message="Alpha Vantage validation succeeded.",
            latency_ms=latency,
            api_key_configured=True,
            auth_type=self.config.auth_type,
            base_url=self.config.base_url or ALPHA_VANTAGE_ENDPOINT,
            validation_endpoint=ALPHA_VANTAGE_ENDPOINT,
            http_status=response.status_code,
            response_excerpt=excerpt,
            diagnostics=common,
        )

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        api_key = self._api_key()
        if not api_key:
            raise ProviderUnavailableError("Alpha Vantage API key is required for execution.")
        symbols = self._symbols_from_request(request)
        if not symbols:
            raise ProviderUnavailableError("Alpha Vantage execution requires a ticker symbol.")
        items: list[AcquisitionItem] = []
        async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
            for symbol in symbols[: request.max_results]:
                params = {"function": "GLOBAL_QUOTE", "symbol": symbol, "apikey": api_key}
                response = await client.get(ALPHA_VANTAGE_ENDPOINT, params=params)
                payload = self._safe_json(response)
                quote = payload.get("Global Quote")
                note = str(payload.get("Note") or "")
                error_message = str(payload.get("Error Message") or "")
                information = str(payload.get("Information") or "")
                if note:
                    raise ProviderUnavailableError("Alpha Vantage rate limit reached. Alpha Vantage rate limit reached.")
                if error_message or information:
                    raise ProviderUnavailableError(error_message or information)
                if response.status_code >= 400 or not isinstance(quote, dict) or not quote:
                    raise ProviderUnavailableError(f"Alpha Vantage execution failed for {symbol}: {self._safe_excerpt(response.text)}")
                items.append(self._item_from_quote(symbol, quote, request))
        return items

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    def metadata(self) -> dict:
        return {
            **super().metadata(),
            "validation_endpoint": ALPHA_VANTAGE_ENDPOINT,
            "execution_endpoint": ALPHA_VANTAGE_ENDPOINT,
        }

    def _item_from_quote(self, symbol: str, quote: dict, request: AcquisitionRequest) -> AcquisitionItem:
        price = quote.get("05. price") or quote.get("05. Price")
        change = quote.get("09. change") or quote.get("09. Change")
        change_percent = quote.get("10. change percent") or quote.get("10. Change Percent")
        latest_day = quote.get("07. latest trading day") or quote.get("07. Latest trading day")
        volume = quote.get("06. volume") or quote.get("06. Volume")
        content = (
            f"Alpha Vantage quote for {symbol}: price {price or 'unknown'}, "
            f"change {change or 'unknown'}, change percent {change_percent or 'unknown'}, "
            f"latest trading day {latest_day or 'unknown'}, volume {volume or 'unknown'}."
        )
        params = urlencode({"function": "GLOBAL_QUOTE", "symbol": symbol})
        source_url = f"{ALPHA_VANTAGE_ENDPOINT}?{params}"
        return AcquisitionItem(
            item_id=stable_id(self.config.provider_id, f"{symbol}:{latest_day or utc_now()}"),
            title=f"Financial quote for {symbol}",
            url=source_url,
            original_url=source_url,
            source_name=self.config.name,
            source_type=self.source_type,
            content=content,
            markdown=f"# Financial quote for {symbol}\n\n{content}\n\nSource: {source_url}",
            summary=content,
            raw_json=quote,
            published_at=latest_day,
            retrieved_at=utc_now(),
            language=request.language,
            metadata={
                "provider_id": self.config.provider_id,
                "real_provider": True,
                "symbol": symbol,
            },
        )

    def _symbols_from_request(self, request: AcquisitionRequest) -> list[str]:
        symbols = [symbol.upper() for symbol in request.symbols if self._looks_like_symbol(symbol)]
        if symbols:
            return symbols
        candidates = [request.query, *request.keywords, *request.company_names]
        for candidate in candidates:
            if candidate and self._looks_like_symbol(candidate):
                return [candidate.upper()]
        return []

    def _looks_like_symbol(self, value: str) -> bool:
        return bool(TICKER_PATTERN.fullmatch(value.strip()))

    def _api_key(self) -> str | None:
        return (
            self.config.environment.get("ALPHA_VANTAGE_API_KEY")
            or self.config.environment.get("ALPHAVANTAGE_API_KEY")
            or env_value("ALPHA_VANTAGE_API_KEY")
            or env_value("ALPHAVANTAGE_API_KEY")
            or self.config.query_params.get("apikey")
        )

    def _base_diagnostics(self, api_key_configured: bool) -> dict[str, object]:
        return {
            "api_key_configured": api_key_configured,
            "auth_type": self.config.auth_type,
            "base_url": self.config.base_url or ALPHA_VANTAGE_ENDPOINT,
            "validation_endpoint": ALPHA_VANTAGE_ENDPOINT,
            "quota_status": self.config.quota_config or self.config.quota or self.config.quota_info,
        }

    def _safe_json(self, response: httpx.Response) -> dict:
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
