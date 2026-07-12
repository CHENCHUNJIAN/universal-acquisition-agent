from time import perf_counter
from typing import Any

import httpx

from app.acquisition.lifecycle import SEC_EDGAR_DEFAULT_EMAIL, sec_edgar_contact_email
from app.acquisition.providers.common import ProviderUnavailableError, RealDataProvider, stable_id
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderTestResult, SourceReliability, utc_now


SEC_EDGAR_VALIDATION_ENDPOINT = "https://data.sec.gov/submissions/CIK0000320193.json"
SEC_COMPANY_TICKERS_ENDPOINT = "https://www.sec.gov/files/company_tickers.json"
SEC_SUBMISSIONS_ENDPOINT = "https://data.sec.gov/submissions/CIK{cik}.json"


class SecEdgarProvider(RealDataProvider):
    source_type = "filing"

    async def validate(self) -> ProviderTestResult:
        return await self.test()

    async def test(self) -> ProviderTestResult:
        start = perf_counter()
        contact_email = sec_edgar_contact_email(self.config)
        if not contact_email:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="CONFIGURATION_REQUIRED",
                message="SEC EDGAR requires a contact email in the User-Agent header.",
                latency_ms=0,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
                validation_endpoint=self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
                suggested_fix="Configure SEC_EDGAR_CONTACT_EMAIL or save a contact email in Provider settings.",
                diagnostics={
                    **self._base_diagnostics(None),
                    "suggested_fix": "Configure SEC_EDGAR_CONTACT_EMAIL or save a contact email in Provider settings.",
                },
            )
        headers = self._headers(contact_email)
        try:
            async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
                response = await client.get(self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT, headers=headers)
        except httpx.HTTPError as exc:
            latency = self._latency(start)
            error_message = str(exc) or exc.__class__.__name__
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message="SEC EDGAR validation request failed.",
                latency_ms=latency,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
                validation_endpoint=self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
                stderr=error_message,
                suggested_fix="Check SEC EDGAR network access and user agent configuration.",
                diagnostics={**self._base_diagnostics(contact_email), "latency_ms": latency, "error": error_message, "suggested_fix": "Check SEC EDGAR network access and user agent configuration."},
            )
        latency = self._latency(start)
        excerpt = response.text[:800]
        payload = self._safe_json(response)
        if response.status_code >= 400:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="HEALTH_CHECK_FAILED",
                message="SEC EDGAR validation failed.",
                latency_ms=latency,
                auth_type=self.config.auth_type,
                base_url=self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
                validation_endpoint=self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
                http_status=response.status_code,
                response_excerpt=excerpt,
                suggested_fix="Check SEC EDGAR endpoint access and user agent contact email.",
                diagnostics={**self._base_diagnostics(contact_email), "latency_ms": latency, "http_status": response.status_code, "response_excerpt": excerpt, "suggested_fix": "Check SEC EDGAR endpoint access and user agent contact email."},
            )
        ok = isinstance(payload, dict) and bool(payload.get("cik"))
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=ok,
            status="READY" if ok else "HEALTH_CHECK_FAILED",
            message="SEC EDGAR validation succeeded." if ok else "SEC EDGAR validation did not return an expected filing payload.",
            latency_ms=latency,
            auth_type=self.config.auth_type,
            base_url=self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
            validation_endpoint=self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
            http_status=response.status_code,
            response_excerpt=excerpt,
            diagnostics={**self._base_diagnostics(contact_email), "latency_ms": latency, "http_status": response.status_code, "response_excerpt": excerpt, "result_count": 1 if ok else 0},
        )

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        if request.task_type != "company_filings":
            raise ProviderUnavailableError(
                f"SEC EDGAR does not support task_type {request.task_type}.",
                diagnostics={"provider_id": self.config.provider_id, "task_type": request.task_type, "supported_task_types": self.config.supported_task_types},
            )
        contact_email = sec_edgar_contact_email(self.config) or SEC_EDGAR_DEFAULT_EMAIL
        headers = self._headers(contact_email)
        ticker_or_cik = self._ticker_or_cik_from_request(request)
        if not ticker_or_cik:
            raise ProviderUnavailableError(
                "SEC EDGAR requires a ticker, CIK, company name, or query for company_filings.",
                diagnostics={
                    "provider_id": self.config.provider_id,
                    "task_type": request.task_type,
                    "symbols": request.symbols,
                    "company_names": request.company_names,
                    "query": request.query,
                    "suggested_fix": "Pass symbols like ['NVDA'], metadata.cik, company_names, or query.",
                },
            )

        async with httpx.AsyncClient(timeout=self.config.timeout_seconds) as client:
            company = await self._resolve_company(client, headers, ticker_or_cik, request)
            submissions = await self._fetch_submissions(client, headers, company["cik_padded"])

        filings = self._recent_filings(submissions, request.max_results)
        if not filings:
            raise ProviderUnavailableError(
                f"SEC EDGAR returned no recent filings for {company['ticker_or_query']}.",
                diagnostics={"provider_id": self.config.provider_id, "task_type": request.task_type, "ticker": company.get("ticker"), "cik": company["cik_padded"], "suggested_fix": "Verify the ticker/CIK and SEC submissions availability."},
            )
        return [self._filing_item(company, filing, request) for filing in filings]

    def metadata(self) -> dict:
        contact_email = sec_edgar_contact_email(self.config) or SEC_EDGAR_DEFAULT_EMAIL
        return {
            **super().metadata(),
            "validation_endpoint": self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
            "contact_email": contact_email,
            "ticker_lookup_endpoint": SEC_COMPANY_TICKERS_ENDPOINT,
            "submissions_endpoint_template": SEC_SUBMISSIONS_ENDPOINT,
        }

    def _headers(self, contact_email: str) -> dict[str, str]:
        headers = dict(self.config.headers)
        headers["User-Agent"] = f"UIAP/1.0 {contact_email}"
        headers.setdefault("Accept-Encoding", "gzip, deflate")
        headers.setdefault("Accept", "application/json")
        return headers

    def _ticker_or_cik_from_request(self, request: AcquisitionRequest) -> str | None:
        cik = str(request.metadata.get("cik") or "").strip()
        if cik:
            return cik
        if request.symbols:
            return request.symbols[0].strip()
        if request.company_names:
            return request.company_names[0].strip()
        if request.query:
            return request.query.strip()
        return None

    async def _resolve_company(self, client: httpx.AsyncClient, headers: dict[str, str], value: str, request: AcquisitionRequest) -> dict[str, Any]:
        normalized = value.strip()
        if normalized.isdigit():
            cik_padded = normalized.zfill(10)
            return {"ticker_or_query": value, "ticker": None, "company_name": request.company_names[0] if request.company_names else value, "cik": int(normalized), "cik_padded": cik_padded}
        try:
            response = await client.get(SEC_COMPANY_TICKERS_ENDPOINT, headers=headers)
        except httpx.TimeoutException as exc:
            raise self._sec_error("SEC EDGAR ticker lookup timed out.", exc, {"endpoint": SEC_COMPANY_TICKERS_ENDPOINT, "ticker_or_query": value, "suggested_fix": "Retry later or check network access to sec.gov."}, status="error_unknown") from exc
        except httpx.HTTPError as exc:
            raise self._sec_error("SEC EDGAR ticker lookup failed.", exc, {"endpoint": SEC_COMPANY_TICKERS_ENDPOINT, "ticker_or_query": value, "suggested_fix": "Check SEC ticker lookup network access and User-Agent."}, status="error_unknown") from exc
        if response.status_code == 429:
            raise self._http_sec_error("SEC EDGAR ticker lookup was rate limited.", response, SEC_COMPANY_TICKERS_ENDPOINT, value, "Wait and retry; SEC may be rate limiting this client.", status="setup_required")
        if response.status_code >= 400:
            raise self._http_sec_error("SEC EDGAR ticker lookup failed.", response, SEC_COMPANY_TICKERS_ENDPOINT, value, "Check SEC ticker endpoint access and User-Agent.")
        payload = self._safe_json(response)
        record = self._find_company_record(payload, normalized)
        if record is None:
            raise ProviderUnavailableError(
                f"SEC EDGAR ticker/company not found: {value}",
                diagnostics={
                    "provider_id": self.config.provider_id,
                    "task_type": request.task_type,
                    "ticker_or_query": value,
                    "endpoint": SEC_COMPANY_TICKERS_ENDPOINT,
                    "suggested_fix": "Use a public company ticker such as NVDA, or pass metadata.cik.",
                },
            )
        cik = int(record["cik_str"])
        return {
            "ticker_or_query": value,
            "ticker": str(record.get("ticker") or "").upper() or None,
            "company_name": record.get("title") or value,
            "cik": cik,
            "cik_padded": str(cik).zfill(10),
        }

    async def _fetch_submissions(self, client: httpx.AsyncClient, headers: dict[str, str], cik_padded: str) -> dict[str, Any]:
        endpoint = SEC_SUBMISSIONS_ENDPOINT.format(cik=cik_padded)
        try:
            response = await client.get(endpoint, headers=headers)
        except httpx.TimeoutException as exc:
            raise self._sec_error("SEC EDGAR submissions fetch timed out.", exc, {"endpoint": endpoint, "cik": cik_padded, "suggested_fix": "Retry later or check network access to data.sec.gov."}, status="error_unknown") from exc
        except httpx.HTTPError as exc:
            raise self._sec_error("SEC EDGAR submissions fetch failed.", exc, {"endpoint": endpoint, "cik": cik_padded, "suggested_fix": "Check SEC submissions endpoint access and User-Agent."}, status="error_unknown") from exc
        if response.status_code == 429:
            raise self._http_sec_error("SEC EDGAR submissions fetch was rate limited.", response, endpoint, cik_padded, "Wait and retry; SEC may be rate limiting this client.", status="setup_required")
        if response.status_code >= 400:
            raise self._http_sec_error("SEC EDGAR submissions fetch failed.", response, endpoint, cik_padded, "Check CIK and SEC submissions endpoint availability.")
        payload = self._safe_json(response)
        if not payload:
            raise ProviderUnavailableError(
                "SEC EDGAR submissions response was not valid JSON.",
                diagnostics={"provider_id": self.config.provider_id, "endpoint": endpoint, "cik": cik_padded, "response_excerpt": response.text[:800], "suggested_fix": "Inspect SEC response body and retry."},
            )
        return payload

    def _find_company_record(self, payload: dict[str, Any], value: str) -> dict[str, Any] | None:
        value_upper = value.upper()
        value_lower = value.lower()
        for record in payload.values():
            if not isinstance(record, dict):
                continue
            ticker = str(record.get("ticker") or "").upper()
            title = str(record.get("title") or "").lower()
            if ticker == value_upper or value_lower in title:
                return record
        return None

    def _recent_filings(self, submissions: dict[str, Any], limit: int) -> list[dict[str, Any]]:
        recent = submissions.get("filings", {}).get("recent", {})
        if not isinstance(recent, dict):
            return []
        forms = recent.get("form") or []
        filing_dates = recent.get("filingDate") or []
        accession_numbers = recent.get("accessionNumber") or []
        primary_documents = recent.get("primaryDocument") or []
        descriptions = recent.get("primaryDocDescription") or []
        items: list[dict[str, Any]] = []
        for index, form in enumerate(forms[: max(1, limit)]):
            items.append(
                {
                    "form": form,
                    "filingDate": self._list_value(filing_dates, index),
                    "accessionNumber": self._list_value(accession_numbers, index),
                    "primaryDocument": self._list_value(primary_documents, index),
                    "primaryDocDescription": self._list_value(descriptions, index),
                }
            )
        return items

    def _filing_item(self, company: dict[str, Any], filing: dict[str, Any], request: AcquisitionRequest) -> AcquisitionItem:
        accession = str(filing.get("accessionNumber") or "")
        form = str(filing.get("form") or "filing")
        filing_date = filing.get("filingDate")
        url = self._filing_url(company["cik"], accession, str(filing.get("primaryDocument") or ""))
        title = f"{company['company_name']} {form}"
        if filing_date:
            title = f"{title} filed {filing_date}"
        raw_json = {**filing, "ticker": company.get("ticker"), "cik": company["cik_padded"], "companyName": company["company_name"]}
        return AcquisitionItem(
            item_id=stable_id(self.config.provider_id, f"{company['cik_padded']}:{accession}:{form}"),
            title=title,
            url=url,
            original_url=url,
            source_name="SEC EDGAR",
            source_type="filing",
            content=filing.get("primaryDocDescription") or title,
            markdown=f"# {title}\n\nForm: {form}\n\nFiling date: {filing_date or 'unknown'}\n\nSource: {url}",
            raw_json=raw_json,
            published_at=filing_date,
            retrieved_at=utc_now(),
            language=request.language,
            citation={"url": url, "retrieved_at": utc_now(), "provider": self.config.provider_id, "source": "SEC EDGAR"},
            source_reliability=SourceReliability(level="A", reason="Official SEC EDGAR filing metadata.", source_type="official_filing"),
            metadata={
                "provider_id": self.config.provider_id,
                "real_provider": True,
                "ticker": company.get("ticker"),
                "cik": company["cik_padded"],
                "accessionNumber": accession,
                "form": form,
                "filingDate": filing_date,
            },
        )

    def _filing_url(self, cik: int, accession: str, primary_document: str) -> str:
        accession_no_dash = accession.replace("-", "")
        cik_no_leading = str(int(cik))
        if primary_document:
            return f"https://www.sec.gov/Archives/edgar/data/{cik_no_leading}/{accession_no_dash}/{primary_document}"
        return f"https://www.sec.gov/Archives/edgar/data/{cik_no_leading}/{accession_no_dash}/"

    def _list_value(self, values: list, index: int):
        return values[index] if index < len(values) else None

    def _sec_error(self, message: str, exc: Exception, diagnostics: dict[str, Any], status: str = "failed") -> ProviderUnavailableError:
        return ProviderUnavailableError(
            f"{message} {str(exc) or repr(exc)}",
            diagnostics={
                "provider_id": self.config.provider_id,
                "exception_type": type(exc).__name__,
                "exception_repr": repr(exc),
                "exception_message": str(exc) or repr(exc),
                **diagnostics,
            },
            status=status,
        )

    def _http_sec_error(self, message: str, response: httpx.Response, endpoint: str, value: str, suggested_fix: str, status: str = "failed") -> ProviderUnavailableError:
        return ProviderUnavailableError(
            f"{message} HTTP {response.status_code}: {response.text[:300] or 'No response body returned.'}",
            diagnostics={
                "provider_id": self.config.provider_id,
                "endpoint": endpoint,
                "ticker_or_cik": value,
                "http_status": response.status_code,
                "response_excerpt": response.text[:800],
                "suggested_fix": suggested_fix,
            },
            status=status,
        )

    def _base_diagnostics(self, contact_email: str | None) -> dict[str, Any]:
        return {
            "auth_type": self.config.auth_type,
            "base_url": self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
            "validation_endpoint": self.config.base_url or SEC_EDGAR_VALIDATION_ENDPOINT,
            "contact_email": contact_email,
        }

    def _safe_json(self, response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json()
        except ValueError:
            return {}
        return payload if isinstance(payload, dict) else {}

    def _latency(self, start: float) -> int:
        return int((perf_counter() - start) * 1000)
