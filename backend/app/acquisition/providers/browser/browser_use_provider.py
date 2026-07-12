import os
from time import perf_counter

from app.acquisition.providers.common import ProviderUnavailableError, RealBrowserProvider
from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderTestResult


class BrowserUseProvider(RealBrowserProvider):
    async def validate(self) -> ProviderTestResult:
        return await self.test()

    async def test(self) -> ProviderTestResult:
        start = perf_counter()
        try:
            import browser_use
            from browser_use import Agent  # noqa: F401
        except Exception as exc:
            message = str(exc) or repr(exc)
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="NOT_INSTALLED",
                message=f"Browser Use dependency is not importable: {message}",
                latency_ms=self._latency(start),
                package_installed=False,
                package_name="browser-use",
                import_error=message,
                install_command=self.config.install_command or "pip install browser-use",
                suggested_fix="Install Browser Use with `pip install browser-use` and install browser dependencies if required.",
                diagnostics={
                    "provider_id": self.config.provider_id,
                    "execution_mode": "direct_connector",
                    "dependency_missing": "browser_use",
                    "install_command": self.config.install_command or "pip install browser-use",
                    "suggested_fix": "Install Browser Use with `pip install browser-use` and install browser dependencies if required.",
                },
            )
        llm_configured = self._llm_configured()
        if not llm_configured:
            return ProviderTestResult(
                provider_id=self.config.provider_id,
                ok=False,
                status="CONFIGURATION_REQUIRED",
                message="Browser Use is importable, but no LLM provider environment variable is configured for agent execution.",
                latency_ms=self._latency(start),
                package_installed=True,
                package_name="browser-use",
                package_version=str(getattr(browser_use, "__version__", "unknown")),
                install_command=self.config.install_command or "pip install browser-use",
                suggested_fix="Configure an LLM provider key such as OPENAI_API_KEY before running Browser Use tasks.",
                diagnostics={
                    "provider_id": self.config.provider_id,
                    "execution_mode": "direct_connector",
                    "package_installed": True,
                    "package_version": str(getattr(browser_use, "__version__", "unknown")),
                    "llm_configured": False,
                    "runner_required": False,
                    "suggested_fix": "Configure an LLM provider key such as OPENAI_API_KEY before running Browser Use tasks.",
                },
            )
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=True,
            status="READY",
            message="Browser Use dependency and LLM configuration are available for direct connector execution.",
            latency_ms=self._latency(start),
            package_installed=True,
            package_name="browser-use",
            package_version=str(getattr(browser_use, "__version__", "unknown")),
            diagnostics={
                "provider_id": self.config.provider_id,
                "execution_mode": "direct_connector",
                "package_installed": True,
                "llm_configured": True,
                "runner_required": False,
            },
        )

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        if request.task_type != "browser_task":
            raise ProviderUnavailableError(
                f"Browser Use does not support task_type {request.task_type}.",
                diagnostics={"provider_id": self.config.provider_id, "task_type": request.task_type, "supported_task_types": self.config.supported_task_types},
            )
        result = await self.test()
        if not result.ok:
            raise ProviderUnavailableError(
                result.message,
                diagnostics={
                    "provider_id": self.config.provider_id,
                    "task_type": request.task_type,
                    "diagnostics": result.diagnostics,
                    "suggested_fix": result.suggested_fix,
                },
                status="setup_required",
            )
        raise ProviderUnavailableError(
            "Browser Use direct execution is not enabled yet because UIAP currently only exposes single acquisition capability and no browser-agent task schema is configured.",
            diagnostics={
                "provider_id": self.config.provider_id,
                "task_type": request.task_type,
                "execution_mode": "direct_connector",
                "runner_required": False,
                "suggested_fix": "Define a browser task schema and allowed-domain authorization before enabling Browser Use execution.",
            },
            status="setup_required",
        )

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    def metadata(self) -> dict:
        return {
            **super().metadata(),
            "execution_mode": "direct_connector",
            "runner_required": False,
            "install_command": self.config.install_command or "pip install browser-use",
        }

    def _llm_configured(self) -> bool:
        return any(os.getenv(name) for name in ("OPENAI_API_KEY", "ANTHROPIC_API_KEY", "AZURE_OPENAI_API_KEY", "GOOGLE_API_KEY"))

    def _latency(self, start: float) -> int:
        return int((perf_counter() - start) * 1000)
