from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "universal-acquisition-agent"
    app_env: str = "local"
    app_host: str = "0.0.0.0"
    backend_port: int = 8100
    frontend_port: int = 3100
    storage_root: Path = Path("storage")
    allow_private_networks: bool = False
    cors_origins_raw: str = Field(
        default="http://localhost:3100,http://127.0.0.1:3100",
        alias="CORS_ORIGINS",
    )

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins_raw.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
