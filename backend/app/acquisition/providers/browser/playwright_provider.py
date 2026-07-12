import re
from time import perf_counter

from app.acquisition.providers.common import ProviderUnavailableError, RealBrowserProvider, stable_id
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderTestResult, SourceReliability, utc_now
from app.acquisition.storage import safe_name
from app.core.config import settings
from app.core.ssrf_guard import validate_url


class PlaywrightProvider(RealBrowserProvider):
    async def validate(self) -> ProviderTestResult:
        return await self.test()

    async def test(self) -> ProviderTestResult:
        start = perf_counter()
        try:
            from playwright.async_api import async_playwright
        except Exception as exc:
            message = str(exc) or repr(exc)
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="NOT_INSTALLED",
                message=f"Playwright dependency is not importable: {message}",
                latency_ms=self._latency(start),
                package_installed=False,
                package_name="playwright",
                import_error=message,
                install_command=self.config.install_command or "pip install playwright",
                suggested_fix="Install Playwright with `pip install playwright`, then run `python -m playwright install chromium`.",
                diagnostics=self._diagnostics(exception_type=type(exc).__name__, exception_repr=repr(exc), exception_message=message),
            )
        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=True)
                page = await browser.new_page()
                response = await page.goto("https://example.com", wait_until="domcontentloaded", timeout=self.config.timeout_seconds * 1000)
                title = await page.title()
                final_url = page.url
                await browser.close()
        except Exception as exc:
            message = str(exc) or repr(exc)
            status = "BROWSER_RUNTIME_REQUIRED" if self._is_browser_runtime_error(exc) else "HEALTH_CHECK_FAILED"
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status=status,
                message=f"Playwright validation page-open failed: {message}",
                latency_ms=self._latency(start),
                package_installed=True,
                package_name="playwright",
                suggested_fix=self._suggested_fix_for_exception(exc),
                diagnostics=self._diagnostics(
                    validation_url="https://example.com",
                    exception_type=type(exc).__name__,
                    exception_repr=repr(exc),
                    exception_message=message,
                    browser_runtime_missing=self._is_browser_runtime_error(exc),
                    suggested_fix=self._suggested_fix_for_exception(exc),
                ),
            )
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=bool(title or final_url),
            status="READY",
            message="Playwright validation succeeded.",
            latency_ms=self._latency(start),
            package_installed=True,
            package_name="playwright",
            http_status=getattr(response, "status", None) if response else None,
            diagnostics=self._diagnostics(
                validation_url="https://example.com",
                title=title,
                final_url=final_url,
                http_status=getattr(response, "status", None) if response else None,
                result_count=1,
            ),
        )

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        if request.task_type != "browser_task":
            raise ProviderUnavailableError(
                f"Playwright does not support task_type {request.task_type}.",
                diagnostics={"provider_id": self.config.provider_id, "task_type": request.task_type, "supported_task_types": self.config.supported_task_types},
            )
        url = self._url_from_request(request)
        if not url:
            raise ProviderUnavailableError(
                "Playwright browser_task requires an http(s) URL in urls or query.",
                diagnostics={"provider_id": self.config.provider_id, "task_type": request.task_type, "suggested_fix": "Provide urls: ['https://example.com'] or query as a URL."},
            )
        validate_url(url)
        try:
            from playwright.async_api import async_playwright
        except Exception as exc:
            raise ProviderUnavailableError(
                f"Playwright dependency is not importable: {str(exc) or repr(exc)}",
                diagnostics=self._diagnostics(dependency_missing="playwright", suggested_fix="Install Playwright with `pip install playwright`, then run `python -m playwright install chromium`."),
                status="setup_required",
            ) from exc
        try:
            async with async_playwright() as playwright:
                browser = await playwright.chromium.launch(headless=True)
                page = await browser.new_page()
                response = await page.goto(url, wait_until="domcontentloaded", timeout=self.config.timeout_seconds * 1000)
                title = await page.title()
                final_url = page.url
                html = await page.content()
                screenshot_path = await self._save_screenshot(page, url)
                await browser.close()
        except Exception as exc:
            message = str(exc) or repr(exc)
            raise ProviderUnavailableError(
                f"Playwright browser task failed for {url}: {message}",
                diagnostics=self._diagnostics(
                    url=url,
                    exception_type=type(exc).__name__,
                    exception_repr=repr(exc),
                    exception_message=message,
                    browser_runtime_missing=self._is_browser_runtime_error(exc),
                    suggested_fix=self._suggested_fix_for_exception(exc),
                ),
                status="setup_required" if self._is_browser_runtime_error(exc) else "failed",
            ) from exc
        content = re.sub(r"<[^>]+>", " ", html).strip()
        markdown = f"# {title or final_url}\n\nFinal URL: {final_url}\n\nSource: {url}"
        return [
            AcquisitionItem(
                item_id=stable_id(self.config.provider_id, final_url or url),
                title=title or final_url or url,
                url=final_url,
                original_url=url,
                source_name=self.config.name,
                source_type="browser",
                content=content,
                markdown=markdown,
                html=html,
                raw_json={"provider": self.config.provider_id, "url": url, "final_url": final_url, "http_status": getattr(response, "status", None) if response else None},
                retrieved_at=utc_now(),
                language=request.language,
                screenshot_path=screenshot_path,
                citation={"url": final_url or url, "retrieved_at": utc_now(), "provider": self.config.provider_id},
                source_reliability=SourceReliability(level="C", reason="Browser-rendered page acquisition.", source_type="browser"),
                metadata={"provider_id": self.config.provider_id, "real_provider": True, "http_status": getattr(response, "status", None) if response else None},
            )
        ]

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    def metadata(self) -> dict:
        return {
            **super().metadata(),
            "execution_mode": "direct_connector",
            "validation_url": "https://example.com",
            "install_command": self.config.install_command or "pip install playwright",
            "runtime_install_command": "python -m playwright install chromium",
        }

    async def _save_screenshot(self, page, url: str) -> str:
        path = settings.storage_root / "screenshots" / f"{safe_name(stable_id(self.config.provider_id, url))}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        await page.screenshot(path=str(path), full_page=True)
        return str(path)

    def _url_from_request(self, request: AcquisitionRequest) -> str | None:
        if request.urls:
            return request.urls[0]
        if request.query and request.query.startswith(("http://", "https://")):
            return request.query
        return None

    def _suggested_fix_for_exception(self, exc: Exception) -> str:
        if self._is_browser_runtime_error(exc):
            return "Install browser dependencies with `python -m playwright install chromium`."
        return "Check Playwright installation, Chromium runtime, and network access to the target URL."

    def _is_browser_runtime_error(self, exc: Exception) -> bool:
        text = f"{type(exc).__name__}: {str(exc)}".lower()
        markers = ("executable doesn't exist", "playwright install", "chromium", "browser_type.launch")
        return any(marker in text for marker in markers)

    def _diagnostics(self, **values) -> dict:
        return {
            "provider_id": self.config.provider_id,
            "execution_mode": "direct_connector",
            "install_command": self.config.install_command or "pip install playwright",
            "runtime_install_command": "python -m playwright install chromium",
            **values,
        }

    def _latency(self, start: float) -> int:
        return int((perf_counter() - start) * 1000)
