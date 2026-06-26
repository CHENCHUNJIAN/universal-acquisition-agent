from abc import ABC, abstractmethod

from app.acquisition.schemas import AcquisitionItem, AcquisitionRequest, ProviderConfig, ProviderTestResult


class BaseProvider(ABC):
    def __init__(self, config: ProviderConfig):
        self.config = config

    @abstractmethod
    async def acquire(self, request: AcquisitionRequest) -> list[AcquisitionItem]:
        raise NotImplementedError

    async def test(self) -> ProviderTestResult:
        return ProviderTestResult(
            provider_id=self.config.provider_id,
            ok=True,
            status="ok",
            message="Provider is configured.",
        )
