from uuid import uuid4

from app.acquisition.deduplicator import Deduplicator
from app.acquisition.normalizer import Normalizer
from app.acquisition.output.service import export_service
from app.acquisition.providers.common import FakeProvider
from app.acquisition.schemas import AcquisitionRequest, AcquisitionResponse, ProviderConfig, RunRecord
from app.acquisition.storage import storage_service


class FakeAcquisitionService:
    def __init__(self) -> None:
        self.normalizer = Normalizer()
        self.deduplicator = Deduplicator()

    async def acquire(self, request: AcquisitionRequest) -> AcquisitionResponse:
        run_id = uuid4().hex
        provider_config = ProviderConfig(
            provider_id="developer_fake",
            name="Developer Fake Provider",
            provider_type="fake",
            supported_task_types=[request.task_type],
            lifecycle_state="READY",
            installed=True,
            api_key_configured=True,
            health_status="ready",
        )
        provider = FakeProvider(provider_config)
        items = await provider.acquire(request)
        items = self.normalizer.normalize(
            self.deduplicator.deduplicate(items)[: request.max_results],
            provider_config.provider_id,
        )
        stored_items = [
            storage_service.store_item(item, request.save_raw, request.save_html, request.save_markdown)
            for item in items
        ]
        run = RunRecord(
            run_id=run_id,
            provider_id=provider_config.provider_id,
            task_type=request.task_type,
            status="completed",
            items=stored_items,
            outputs=[],
            errors=[],
            request=request,
        )
        outputs = [record.model_dump() for record in export_service.export(run, request.output_formats)]
        run.outputs = outputs
        storage_service.save_run(run)
        return AcquisitionResponse(**run.model_dump(exclude={"request"}))


fake_acquisition_service = FakeAcquisitionService()
