import asyncio
import re

from app.acquisition.providers.common import ProviderUnavailableError, RealCrawlProvider, stable_id
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderTestResult, utc_now
from app.core.ssrf_guard import validate_url


class ScraplingProvider(RealCrawlProvider):
    async def test(self) -> ProviderTestResult:
        try:
            from scrapling import Fetcher  # noqa: F401
        except Exception as exc:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="NOT_INSTALLED",
                message=f"Scrapling dependency is incomplete: {exc}",
            )
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=True,
            status="READY",
            message="Scrapling Fetcher is importable.",
        )

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        urls = request.urls or ([request.query] if request.query and request.query.startswith(("http://", "https://")) else [])
        if not urls:
            raise ProviderUnavailableError("Scrapling requires at least one URL.")
        items: list[AcquisitionItem] = []
        for url in urls[: request.max_results]:
            validate_url(url)
            item = await asyncio.to_thread(self._fetch_url, url, request)
            items.append(item)
        return items

    def _fetch_url(self, url: str, request: AcquisitionRequest) -> AcquisitionItem:
        from scrapling import Fetcher

        response = Fetcher.get(url)
        status = getattr(response, "status", None)
        if status and int(status) >= 400:
            raise ProviderUnavailableError(f"Scrapling fetch failed with HTTP status {status}.")
        html = str(getattr(response, "html_content", "") or "")
        text = str(response.get_all_text(separator="\n", strip=True)) if hasattr(response, "get_all_text") else ""
        title = self._extract_title(html) or url
        markdown = f"# {title}\n\n{text[:8000]}\n\nSource: {url}"
        return AcquisitionItem(
            item_id=stable_id(self.config.provider_id, url),
            title=title,
            url=url,
            original_url=url,
            source_name=self.config.name,
            source_type="webpage",
            content=text,
            markdown=markdown,
            html=html,
            summary=text[:500] if text else None,
            raw_json={"provider": self.config.provider_id, "status": status, "url": url},
            retrieved_at=utc_now(),
            language=request.language,
            metadata={
                "provider_id": self.config.provider_id,
                "real_provider": True,
                "max_depth": request.max_depth,
                "max_pages": request.max_pages,
            },
        )

    def _extract_title(self, html: str) -> str | None:
        match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
        if not match:
            return None
        return re.sub(r"\s+", " ", match.group(1)).strip()
