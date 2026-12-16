from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables / `.env`."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "ProjectSynapse Proposal Intelligence API"
    APP_VERSION: str = "0.1.0"
    API_V1_PREFIX: str = "/api/v1"

    # Database
    DATABASE_URL: str = (
        "postgresql+psycopg://synapse:synapse_dev_password@localhost:5432/synapse"
    )
    DB_ECHO: bool = False

    # MinIO / S3-Compatible Object Storage
    MINIO_ENDPOINT: str = "http://localhost:9000"
    MINIO_ACCESS_KEY: str = "minioadmin"
    MINIO_SECRET_KEY: str = "minioadmin"
    MINIO_BUCKET: str = "synapse-proposals"
    MINIO_REGION: str = "us-east-1"
    MINIO_SECURE: bool = False

    # Proposal DNA Extractor
    DNA_EXTRACTOR_PROVIDER: Literal["mock", "openai_compatible", "groq", "gemini"] = "mock"
    LLM_API_KEY: str | None = None
    LLM_MODEL: str = "gemini-3.5-flash-lite"
    LLM_BASE_URL: str | None = None
    LLM_TIMEOUT_SECONDS: float = 60.0

    # Upload validation
    MAX_UPLOAD_SIZE_MB: int = Field(default=20, ge=1, le=200)
    ALLOWED_EXTENSIONS: tuple[str, ...] = (".pdf", ".docx")

    # CORS
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # Multi-tenancy dev placeholders
    # TODO(auth): Replace dev defaults with verified OAuth2/JWT claims & RBAC.
    DEFAULT_TENANT_ID: str = "default-university"
    DEFAULT_USER_ID: str = "dev-user"

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
