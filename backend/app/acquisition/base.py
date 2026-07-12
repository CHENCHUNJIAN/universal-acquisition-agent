from abc import ABC, abstractmethod

from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderConfig, ProviderTestResult


class BaseProvider(ABC):
    def __init__(self, config: ProviderConfig):
        self.config = config

    @abstractmethod
    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        raise NotImplementedError

    async def execute(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        return await self.acquire(request)

    async def validate(self) -> ProviderTestResult:
        return await self.test()

    async def test(self) -> ProviderTestResult:
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=True,
            status="ok",
            message="Provider is configured.",
        )

    async def health(self) -> ProviderTestResult:
        return await self.validate()

    def metadata(self) -> dict:
        return {
            "provider_id": self.config.provider_id,
            "name": self.config.name,
            "provider_type": self.config.provider_type,
            "supported_task_types": self.config.supported_task_types,
            "supported_intents": self.config.supported_intents,
            "supported_capabilities": self.config.supported_capabilities,
        }
