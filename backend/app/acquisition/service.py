from uuid import uuid4

from app.acquisition.deduplicator import Deduplicator
from app.acquisition.lifecycle import actionable_message
from app.acquisition.normalizer import Normalizer
from app.acquisition.output.service import export_service
from app.acquisition.provider_factory import create_provider
from app.acquisition.registry import registry
from app.acquisition.schemas import AcquisitionRequest, AcquisitionResponse, RunRecord
from app.acquisition.storage import storage_service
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
                request=request,
            )
            storage_service.save_run(run)
            return AcquisitionResponse(**run.model_dump(exclude={"request"}))
        for provider_config in providers:
            selected_provider_id = provider_config.provider_id
            if provider_config.lifecycle_state != "READY":
                errors.append(actionable_message(provider_config))
                if not request.fallback_enabled:
                    break
                continue
            provider = create_provider(provider_config)
            try:
                acquired = await provider.acquire(request)
                items = self.normalizer.normalize(acquired, provider_config.provider_id)
                items = self.deduplicator.deduplicate(items)[: request.max_results]
                break
            except Exception as exc:
                errors.append(f"{provider_config.provider_id}: {exc}")
                if not request.fallback_enabled:
                    break
        if not items:
            run = RunRecord(
                run_id=run_id,
                provider_id=selected_provider_id,
                task_type=request.task_type,
                status="failed",
                items=[],
                outputs=[],
                errors=errors or ["No READY provider produced acquisition results."],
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
            request=request,
        )
        outputs = [record.model_dump() for record in export_service.export(run, request.output_formats)]
        run.outputs = outputs
        storage_service.save_run(run)
        return AcquisitionResponse(**run.model_dump(exclude={"request"}))


acquisition_service = AcquisitionService()
