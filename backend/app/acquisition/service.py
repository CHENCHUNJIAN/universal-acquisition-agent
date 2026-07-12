from uuid import uuid4
import traceback

from app.acquisition.deduplicator import Deduplicator
from app.acquisition.connectors import create_connector
from app.acquisition.lifecycle import actionable_message, validate_provider
from app.acquisition.normalizer import Normalizer
from app.acquisition.output.service import export_service
from app.acquisition.providers.common import ProviderUnavailableError
from app.acquisition.readiness import provider_readiness
from app.acquisition.registry import registry
from app.acquisition.schemas import AcquisitionRequest, AcquisitionResponse, ExecutionTraceEntry, ProviderConfig, RunRecord
from app.acquisition.storage import storage_service
from app.core.config import settings
from app.core.ssrf_guard import validate_url


class AcquisitionService:
    def __init__(self) -> None:
        self.normalizer = Normalizer()
        self.deduplicator = Deduplicator()

    async def acquire(self, request: AcquisitionRequest) -> AcquisitionResponse:
        for url in request.urls:
            validate_url(url)
        run_id = uuid4().hex
        errors: list[str] = []
        execution_trace: list[ExecutionTraceEntry] = self._skipped_preferred_sources(request)
        execution_trace.extend(self._skipped_excluded_sources(request))
        selected_provider_id: str | None = None
        items = []
        providers = registry.route(
            request.task_type,
            request.preferred_providers,
            request.excluded_providers,
            request.fallback_enabled,
        )
        if not providers:
            run = RunRecord(
                run_id=run_id,
                provider_id=None,
                task_type=request.task_type,
                status="failed",
                items=[],
                outputs=[],
                errors=["No enabled provider is configured for this task type."],
                execution_trace=execution_trace,
                request=request,
            )
            storage_service.save_run(run)
            return AcquisitionResponse(**run.model_dump(exclude={"request"}))
        for index, provider_config in enumerate(providers):
            selected_provider_id = provider_config.provider_id
            provider_config = await self._auto_validate_if_expired(provider_config)
            fallback_from = providers[index - 1].provider_id if index > 0 else None
            fallback_to = providers[index + 1].provider_id if request.fallback_enabled and index + 1 < len(providers) else None
            if self._is_over_quota(provider_config.quota or provider_config.quota_info):
                message = f"Provider: {provider_config.name}\nStatus: OVER_QUOTA\nPlease increase quota or configure a fallback provider."
                errors.append(message)
                execution_trace.append(
                    self._trace_entry(
                        provider_config,
                        "setup_required",
                        error=message,
                        request=request,
                        fallback_from=fallback_from,
                        fallback_to=fallback_to,
                        diagnostics={"failure_kind": "setup_required", "quota": provider_config.quota or provider_config.quota_info},
                    )
                )
                if not request.fallback_enabled:
                    break
                continue
            ready, readiness_reason, readiness_diagnostics = provider_readiness(provider_config, request.task_type)
            if not ready:
                if provider_config.lifecycle_state != "READY":
                    message = actionable_message(provider_config)
                else:
                    message = f"Provider: {provider_config.name}\nStatus: NOT_PRODUCT_READY\n\n{readiness_reason}"
                errors.append(message)
                execution_trace.append(
                    self._trace_entry(
                        provider_config,
                        "setup_required",
                        error=message,
                        request=request,
                        fallback_from=fallback_from,
                        fallback_to=fallback_to,
                        diagnostics={
                            "failure_kind": "setup_required",
                            "product_ready": False,
                            "readiness_reason": readiness_reason,
                            **readiness_diagnostics,
                        },
                    )
                )
                if not request.fallback_enabled:
                    break
                continue
            if provider_config.lifecycle_state != "READY":
                message = actionable_message(provider_config)
                errors.append(message)
                execution_trace.append(
                    self._trace_entry(
                        provider_config,
                        "setup_required",
                        error=message,
                        request=request,
                        fallback_from=fallback_from,
                        fallback_to=fallback_to,
                        diagnostics={
                            "failure_kind": "setup_required",
                            "lifecycle_state": provider_config.lifecycle_state,
                            "health_status": provider_config.health_status,
                            "validation_message": provider_config.validation_message,
                        },
                    )
                )
                if not request.fallback_enabled:
                    break
                continue
            connector = create_connector(provider_config)
            try:
                acquired = await connector.execute(request)
                items = self.normalizer.normalize(acquired, provider_config.provider_id)
                items = self.deduplicator.deduplicate(items)[: request.max_results]
                diagnostics = self._success_diagnostics(items, request)
                execution_trace.append(
                    self._trace_entry(
                        provider_config,
                        "completed",
                        request=request,
                        fallback_from=fallback_from,
                        diagnostics=diagnostics,
                    )
                )
                break
            except Exception as exc:
                error, diagnostics = self._exception_diagnostics(provider_config, request, exc)
                errors.append(error)
                execution_trace.append(
                    self._trace_entry(
                        provider_config,
                        "failed",
                        error=error,
                        request=request,
                        fallback_from=fallback_from,
                        fallback_to=fallback_to,
                        diagnostics=diagnostics,
                    )
                )
                if not request.fallback_enabled:
                    break
        if not items:
            status = self._failure_status(execution_trace)
            run = RunRecord(
                run_id=run_id,
                provider_id=selected_provider_id,
                task_type=request.task_type,
                status=status,
                items=[],
                outputs=[],
                errors=errors or ["No READY provider produced acquisition results."],
                execution_trace=execution_trace,
                request=request,
            )
            storage_service.save_run(run)
            return AcquisitionResponse(**run.model_dump(exclude={"request"}))
        stored_items = [
            storage_service.store_item(item, request.save_raw, request.save_html, request.save_markdown)
            for item in items
        ]
        stored_items = self.normalizer.normalize(stored_items, selected_provider_id or "unknown")
        run = RunRecord(
            run_id=run_id,
            provider_id=selected_provider_id,
            task_type=request.task_type,
            status="completed" if stored_items else "empty",
            items=stored_items,
            outputs=[],
            errors=errors,
            execution_trace=execution_trace,
            request=request,
        )
        outputs = [record.model_dump() for record in export_service.export(run, request.output_formats)]
        run.outputs = outputs
        storage_service.save_run(run)
        return AcquisitionResponse(**run.model_dump(exclude={"request"}))

    def _is_over_quota(self, quota: dict) -> bool:
        requests_used = int(quota.get("requests_used", 0) or 0)
        daily_limit = quota.get("daily_limit")
        monthly_limit = quota.get("monthly_limit")
        if daily_limit is not None and requests_used >= int(daily_limit):
            return True
        if monthly_limit is not None and requests_used >= int(monthly_limit):
            return True
        return False

    def _skipped_preferred_sources(self, request: AcquisitionRequest) -> list[ExecutionTraceEntry]:
        trace: list[ExecutionTraceEntry] = []
        requested = request.metadata.get("requested_preferred_data_sources") or request.preferred_providers
        decision_trace = request.metadata.get("decision_trace") or {}
        selected_provider_id = self._selected_provider_id(decision_trace)
        seen: set[str] = set()
        for source in requested:
            provider = self._provider_for_source(str(source))
            key = provider.provider_id if provider else str(source).lower()
            if key in seen:
                continue
            seen.add(key)
            if provider is None:
                trace.append(
                    ExecutionTraceEntry(
                        provider_id=str(source),
                        status="skipped",
                        reason="Preferred data source is not configured.",
                        skipped_provider_id=str(source),
                        skip_reason="Preferred data source is not configured.",
                        decision_policy=decision_trace.get("selected_policy"),
                        selected_provider_id=selected_provider_id,
                        capability_or_task_type=request.task_type,
                        diagnostics={"task_type": request.task_type, "request_summary": self._request_summary(request)},
                    )
                )
                continue
            if provider.fake_mode or provider.provider_type == "fake":
                reason = "Developer fake providers are not allowed in Product API execution."
                trace.append(
                    ExecutionTraceEntry(
                        provider_id=provider.provider_id,
                        status="skipped",
                        reason=reason,
                        skipped_provider_id=provider.provider_id,
                        skip_reason=reason,
                        decision_policy=decision_trace.get("selected_policy"),
                        selected_provider_id=selected_provider_id,
                        provider_lifecycle_state=provider.lifecycle_state,
                        capability_or_task_type=request.task_type,
                        diagnostics={
                            "task_type": request.task_type,
                            "fake_mode": True,
                            "request_summary": self._request_summary(request),
                        },
                    )
                )
                continue
            ready, readiness_reason, readiness_diagnostics = provider_readiness(provider, request.task_type)
            if not ready:
                trace.append(
                    ExecutionTraceEntry(
                        provider_id=provider.provider_id,
                        status="skipped",
                        reason=readiness_reason,
                        skipped_provider_id=provider.provider_id,
                        skip_reason=readiness_reason,
                        decision_policy=decision_trace.get("selected_policy"),
                        selected_provider_id=selected_provider_id,
                        provider_lifecycle_state=provider.lifecycle_state,
                        capability_or_task_type=request.task_type,
                        diagnostics={
                            "task_type": request.task_type,
                            "product_ready": False,
                            "readiness_reason": readiness_reason,
                            "request_summary": self._request_summary(request),
                            **readiness_diagnostics,
                        },
                    )
                )
                continue
            if request.task_type not in provider.supported_task_types:
                supported = ", ".join(provider.supported_task_types) or "no task types"
                trace.append(
                    ExecutionTraceEntry(
                        provider_id=provider.provider_id,
                        status="skipped",
                        reason=f"Does not support task_type {request.task_type}",
                        skipped_provider_id=provider.provider_id,
                        skip_reason=f"Does not support task_type {request.task_type}",
                        decision_policy=decision_trace.get("selected_policy"),
                        selected_provider_id=selected_provider_id,
                        provider_lifecycle_state=provider.lifecycle_state,
                        capability_or_task_type=request.task_type,
                        diagnostics={
                            "task_type": request.task_type,
                            "supported_task_types": provider.supported_task_types,
                            "message": f"{provider.name} supports {supported}, not {request.task_type}.",
                            "request_summary": self._request_summary(request),
                        },
                    )
                )
        return trace

    def _skipped_excluded_sources(self, request: AcquisitionRequest) -> list[ExecutionTraceEntry]:
        trace: list[ExecutionTraceEntry] = []
        decision_trace = request.metadata.get("decision_trace") or {}
        selected_provider_id = self._selected_provider_id(decision_trace)
        for provider_id in request.excluded_providers:
            provider = self._provider_for_source(str(provider_id))
            resolved_provider_id = provider.provider_id if provider else str(provider_id)
            reason = "Provider was excluded by task request or decision policy."
            trace.append(
                ExecutionTraceEntry(
                    provider_id=resolved_provider_id,
                    status="skipped",
                    reason=reason,
                    skipped_provider_id=resolved_provider_id,
                    skip_reason=reason,
                    decision_policy=decision_trace.get("selected_policy"),
                    selected_provider_id=selected_provider_id,
                    provider_lifecycle_state=provider.lifecycle_state if provider else None,
                    capability_or_task_type=request.task_type,
                    diagnostics={
                        "task_type": request.task_type,
                        "excluded_provider_id": resolved_provider_id,
                        "request_summary": self._request_summary(request),
                    },
                )
            )
        return trace

    def _provider_for_source(self, source: str) -> ProviderConfig | None:
        normalized = source.strip().lower()
        for raw in registry.list_providers(masked=False):
            provider = registry.get_provider(raw["provider_id"])
            if provider.provider_id.lower() == normalized or provider.name.lower() == normalized:
                return provider
        return None

    def _trace_entry(
        self,
        provider: ProviderConfig,
        status: str,
        *,
        reason: str | None = None,
        error: str | None = None,
        fallback_from: str | None = None,
        fallback_to: str | None = None,
        diagnostics: dict | None = None,
        request: AcquisitionRequest | None = None,
    ) -> ExecutionTraceEntry:
        decision_trace = request.metadata.get("decision_trace") if request else None
        decision_trace = decision_trace or (diagnostics.get("decision_trace") if diagnostics else None)
        decision_trace = decision_trace or {}
        selected_provider_id = self._selected_provider_id(decision_trace)
        task_type = (diagnostics or {}).get("task_type") or (request.task_type if request else None)
        capability_or_task_type = task_type or (provider.supported_task_types[0] if provider.supported_task_types else None)
        skip_reason = reason if status == "skipped" else (error if status == "setup_required" else None)
        return ExecutionTraceEntry(
            provider_id=provider.provider_id,
            status=status,
            reason=reason,
            error=error,
            decision_policy=decision_trace.get("selected_policy"),
            selected_provider_id=selected_provider_id,
            attempted_provider_id=provider.provider_id if status != "skipped" else None,
            skipped_provider_id=provider.provider_id if status in {"skipped", "setup_required"} else None,
            skip_reason=skip_reason,
            fallback_from=fallback_from,
            fallback_to=fallback_to,
            provider_lifecycle_state=provider.lifecycle_state,
            capability_or_task_type=capability_or_task_type,
            diagnostics={
                "provider_id": provider.provider_id,
                "task_type": task_type,
                "decision_policy": decision_trace.get("selected_policy"),
                "selected_provider_id": selected_provider_id,
                "attempted_provider_id": provider.provider_id if status != "skipped" else None,
                "skipped_provider_id": provider.provider_id if status in {"skipped", "setup_required"} else None,
                "skip_reason": skip_reason,
                "fallback_from": fallback_from,
                "fallback_to": fallback_to,
                "provider_lifecycle_state": provider.lifecycle_state,
                "capability_or_task_type": capability_or_task_type,
                **(diagnostics or {}),
            },
        )

    def _selected_provider_id(self, decision_trace: dict) -> str | None:
        for candidate in decision_trace.get("candidate_sources", []):
            if candidate.get("selected"):
                return candidate.get("provider_id")
        return None

    def _exception_diagnostics(
        self,
        provider: ProviderConfig,
        request: AcquisitionRequest,
        exc: Exception,
    ) -> tuple[str, dict]:
        exception_message = str(exc) or repr(exc)
        diagnostics = {
            "provider_id": provider.provider_id,
            "task_type": request.task_type,
            "request_summary": self._request_summary(request),
            "exception_type": type(exc).__name__,
            "exception_repr": repr(exc),
            "exception_message": exception_message,
            "failure_kind": "failed",
        }
        provider_diagnostics = getattr(exc, "diagnostics", None)
        if isinstance(provider_diagnostics, dict):
            diagnostics.update(provider_diagnostics)
        provider_status = getattr(exc, "status", None)
        if provider_status in {"setup_required", "error_unknown", "failed"}:
            diagnostics["failure_kind"] = provider_status
        elif not isinstance(exc, ProviderUnavailableError):
            diagnostics["failure_kind"] = "error_unknown"

        response = getattr(exc, "response", None)
        if response is not None:
            diagnostics.setdefault("http_status", getattr(response, "status_code", None))
            text = getattr(response, "text", None)
            if text:
                diagnostics.setdefault("response_excerpt", str(text)[:800])
        if self._include_traceback():
            diagnostics["traceback"] = traceback.format_exc()

        error = f"{provider.provider_id}: {exception_message}"
        if not exception_message:
            error = f"{provider.provider_id}: {repr(exc)}"
        return error, diagnostics

    def _request_summary(self, request: AcquisitionRequest) -> dict:
        return {
            "task_type": request.task_type,
            "has_query": bool(request.query),
            "keyword_count": len(request.keywords),
            "url_count": len(request.urls),
            "max_results": request.max_results,
            "language": request.language,
            "intent": request.metadata.get("intent"),
        }

    def _success_diagnostics(self, items: list, request: AcquisitionRequest) -> dict:
        diagnostics = {"item_count": len(items), "request_summary": self._request_summary(request)}
        if not items:
            return diagnostics
        metadata = items[0].metadata or {}
        for key in (
            "api_key_configured",
            "http_status",
            "response_excerpt",
            "error",
            "scoped_capability",
            "page_type",
            "extracted_article_count",
        ):
            if key in metadata:
                diagnostics[key] = metadata[key]
        return diagnostics

    def _failure_status(self, execution_trace: list[ExecutionTraceEntry]) -> str:
        attempted = [entry for entry in execution_trace if entry.status != "skipped"]
        if not attempted:
            return "failed"
        failure_kinds = {entry.diagnostics.get("failure_kind") for entry in attempted}
        if failure_kinds and failure_kinds <= {"setup_required"}:
            return "setup_required"
        if "error_unknown" in failure_kinds:
            return "error_unknown"
        return "failed"

    def _include_traceback(self) -> bool:
        return settings.app_env.lower() in {"local", "dev", "development", "test"}

    async def _auto_validate_if_expired(self, provider_config: ProviderConfig) -> ProviderConfig:
        if provider_config.lifecycle_state != "VALIDATION_EXPIRED":
            return provider_config
        connector = create_connector(provider_config)
        result = await validate_provider(connector, provider_config)
        registry.upsert_provider(provider_config)
        provider_config.diagnostics = result.diagnostics
        if result.ok:
            provider_config.lifecycle_state = "READY"
            provider_config.health_status = "ready"
        return provider_config


acquisition_service = AcquisitionService()
