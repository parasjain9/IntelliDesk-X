from functools import lru_cache
import json

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Environment-based application configuration for IntelliDesk X."""

    app_name: str = "IntelliDesk X"
    app_description: str = "AI-Powered Customer Support Intelligence Platform API"
    app_version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False

    # Comma-separated list (e.g. "http://localhost:3000,http://localhost:5173")
    # or JSON array string of allowed CORS origins.
    cors_allowed_origins: str = "http://localhost:3000,http://localhost:5173"

    # Environment-configurable SQLAlchemy database connection URL.
    # Override via DATABASE_URL in .env or the shell environment.
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/intellidesk_x"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        """Parse CORS_ALLOWED_ORIGINS into a clean list of origin strings."""
        raw = self.cors_allowed_origins.strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance so configuration is loaded once."""
    return Settings()
