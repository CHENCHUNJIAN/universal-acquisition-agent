from app.acquisition.base import BaseProvider
from app.acquisition.connectors.registry import create_connector
from app.acquisition.schemas import ProviderConfig


def create_provider(config: ProviderConfig) -> BaseProvider:
    return create_connector(config)
