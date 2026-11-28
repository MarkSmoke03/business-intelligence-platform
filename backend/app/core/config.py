"""Application configuration loaded from environment variables (and an optional .env file)."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "LedgerLens API"
    app_version: str = "0.1.0"
    app_env: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    database_url: str = "postgresql+psycopg://ledgerlens:ledgerlens@localhost:5432/ledgerlens"
    test_database_url: str = (
        "postgresql+psycopg://ledgerlens:ledgerlens@localhost:5432/ledgerlens_test"
    )

    # Stored as a raw comma-separated string; use `cors_origin_list` to read it.
    cors_origins: str = "http://localhost:3000"

    import_storage_dir: Path = Field(default=Path("./storage/imports"))
    import_max_file_size_mb: int = 10
    import_max_rows: int = 50_000
    import_preview_rows: int = 20
    import_max_stored_errors: int = 1_000

    # Authentication
    session_ttl_hours: int = 24 * 7
    login_max_failures: int = 5  # per email address ...
    login_lockout_minutes: int = 15  # ... within this window

    @field_validator("import_storage_dir")
    @classmethod
    def _resolve_storage_dir(cls, value: Path) -> Path:
        return value if value.is_absolute() else (BACKEND_ROOT / value).resolve()

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def import_max_file_size_bytes(self) -> int:
        return self.import_max_file_size_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    return Settings()
