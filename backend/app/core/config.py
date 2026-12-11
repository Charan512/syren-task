"""Application settings using pydantic-settings."""
from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "FreshFizz Smart Sales Assistant"
    app_version: str = "1.1.0"
    app_env: str = "local"
    log_level: str = "INFO"

    database_url: str = "postgresql://freshfizz_app@localhost:5432/freshfizz"
    use_in_memory_db: bool = False

    llm_provider: str = "gemini"
    gemini_model: str = "gemini-3.5-flash-lite"
    google_api_key: str = ""
    mock_llm: bool = True
    llm_timeout_seconds: float = 10.0

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    demo_today: str = "2026-12-11"

    @property
    def cors_origin_list(self) -> List[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_live_llm_enabled(self) -> bool:
        """Return True only when MOCK_LLM is disabled and an API key is configured."""
        return (not self.mock_llm) and bool(self.google_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
