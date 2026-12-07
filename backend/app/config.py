"""
Configuration centralisée via pydantic-settings.
Lit les variables d'environnement (ou .env via python-dotenv).
"""

from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings

# Chercher le .env à la racine du monorepo (parent de backend/)
_env_file = Path(__file__).resolve().parent.parent.parent / ".env"

_DEFAULT_JWT_SECRET = "dev-secret-change-me-in-production"


class Settings(BaseSettings):
    # "production" enables the startup safety checks below
    ENVIRONMENT: str = "development"

    # Database
    DATABASE_URL: str = "postgresql://regatta:regatta_dev@localhost:5432/regatta"

    # Redis (Celery broker)
    REDIS_URL: str = "redis://localhost:6379/0"

    # S3-compatible storage
    S3_ENDPOINT: str = "http://localhost:9000"
    S3_ACCESS_KEY: str = "minioadmin"
    S3_SECRET_KEY: str = "minioadmin"
    S3_BUCKET: str = "regatta"

    # JWT Auth
    JWT_SECRET: str = _DEFAULT_JWT_SECRET
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # API Keys (audit pipeline)
    MISTRAL_API_KEY: str = ""
    GEMINI_API_KEY: str = ""

    # Upload limits
    MAX_UPLOAD_SIZE_MB: int = 50

    model_config = {
        "env_file": str(_env_file),
        "env_file_encoding": "utf-8",
        "case_sensitive": True,
    }

    @model_validator(mode="after")
    def _check_production_secrets(self) -> "Settings":
        """Refuse to start in production with a missing or default JWT secret."""
        if self.ENVIRONMENT.lower() == "production" and self.JWT_SECRET.strip() in (
            "",
            _DEFAULT_JWT_SECRET,
        ):
            raise ValueError(
                "JWT_SECRET must be set to a strong random value in production "
                "(generate one with: openssl rand -hex 32)"
            )
        return self


settings = Settings()
