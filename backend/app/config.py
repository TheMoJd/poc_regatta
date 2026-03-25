"""
Configuration centralisée via pydantic-settings.
Lit les variables d'environnement (ou .env via python-dotenv).
"""

from pathlib import Path
from pydantic_settings import BaseSettings

# Chercher le .env à la racine du monorepo (parent de backend/)
_env_file = Path(__file__).resolve().parent.parent.parent / ".env"


class Settings(BaseSettings):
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
    JWT_SECRET: str = "dev-secret-change-me-in-production"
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


settings = Settings()
