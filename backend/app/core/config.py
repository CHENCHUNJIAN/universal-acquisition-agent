from functools import lru_cache
from pathlib import Path
import shutil

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]
LEGACY_BACKEND_STORAGE_ROOT = PROJECT_ROOT / "backend" / "storage"


class Settings(BaseSettings):
    app_name: str = "universal-acquisition-agent"
    app_env: str = "local"
    app_host: str = "0.0.0.0"
    backend_port: int = 8100
    frontend_port: int = 3100
    capability_runtime_enabled: bool = Field(default=False, alias="UIAP_CAPABILITY_RUNTIME_ENABLED")
    storage_root: Path = Field(default=PROJECT_ROOT / "storage", alias="STORAGE_ROOT")
    allow_private_networks: bool = False
    cors_origins_raw: str = Field(
        default="http://localhost:3100,http://127.0.0.1:3100",
        alias="CORS_ORIGINS",
    )

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    def model_post_init(self, __context) -> None:
        if self.storage_root.is_absolute():
            self.storage_root = self.storage_root.resolve()
        else:
            self.storage_root = (PROJECT_ROOT / self.storage_root).resolve()

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins_raw.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()


def migrate_legacy_config_file(file_name: str) -> None:
    target = settings.storage_root / "config" / file_name
    legacy = LEGACY_BACKEND_STORAGE_ROOT / "config" / file_name
    if target.exists() or not legacy.exists():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(legacy, target)
