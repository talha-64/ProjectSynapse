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
    APP_VERSION: str = "0.2.0"
    API_V1_PREFIX: str = "/api/v1"
    APP_ENV: Literal["development", "test", "production"] = "development"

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
    DNA_EXTRACTOR_PROVIDER: Literal["mock", "openai_compatible", "gemini"] = "mock"
    LLM_API_KEY: str | None = None
    LLM_MODEL: str = "gemini-2.0-flash"
    LLM_BASE_URL: str | None = None
    LLM_TIMEOUT_SECONDS: float = 60.0

    # Embeddings & Multi-Factor Similarity (Feature Slice 2)
    EMBEDDING_PROVIDER: Literal["local", "openai_compatible", "gemini"] = "local"
    EMBEDDING_MODEL: str = "synapse-local-hash-v1"
    EMBEDDING_DIMENSION: int = Field(default=384, ge=64, le=3072)
    SIMILARITY_TOP_K: int = Field(default=20, ge=1, le=100)
    SIMILARITY_AUTO_REFRESH_LIMIT: int = Field(default=20, ge=0, le=200)

    # Neo4j Knowledge Graph & Lineage (Feature Slice 3)
    NEO4J_ENABLED: bool = False
    NEO4J_URI: str = "bolt://localhost:7687"
    NEO4J_USER: str = "neo4j"
    NEO4J_PASSWORD: str = "synapse_neo4j_dev"
    NEO4J_DATABASE: str = "neo4j"
    NEO4J_TIMEOUT_SECONDS: float = Field(default=5.0, ge=1.0, le=30.0)

    # Auth & Security Gateway
    JWT_SECRET_KEY: str = "dev-insecure-change-me-in-production-min-32-bytes"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1, le=1440)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=14, ge=1, le=90)
    PASSWORD_RESET_EXPIRE_MINUTES: int = Field(default=30, ge=5, le=240)
    AUTH_RATE_LIMIT_REQUESTS: int = Field(default=10, ge=1, le=1000)
    AUTH_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1, le=3600)

    # Strictly gated dev-header fallback (ONLY honored when APP_ENV=development AND True)
    ALLOW_DEV_HEADER_AUTH: bool = False
    # TEMPORARY TEST BYPASS (local dev only — REVERT TO False before showcase/production)
    ALLOW_UPLOAD_WITHOUT_SUPERVISOR: bool = True

    # Workspace & Upload Defaults (aligned with Figma 21:104)
    DEFAULT_WORKSPACE_SLUG: str = "default-university"
    DEFAULT_WORKSPACE_NAME: str = "Computer Science · FYP Workspace"
    DEFAULT_WORKSPACE_DESCRIPTION: str = (
        "Final Year Project proposals, novelty analysis, and defense reviews."
    )
    MAX_UPLOAD_SIZE_MB: int = Field(default=50, ge=1, le=200)
    DEFAULT_MIN_SIMILARITY_SCORE_PCT: int = Field(default=15, ge=0, le=100)
    ALLOWED_EXTENSIONS: tuple[str, ...] = (".pdf", ".docx")

    # CORS
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://127.0.0.1:5173"]
    )

    # Legacy dev fallback identifiers (only used when dev-header auth is explicitly enabled)
    DEFAULT_TENANT_ID: str = "default-university"
    DEFAULT_USER_ID: str = "dev-user"

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def is_supervisor_upload_gate_bypassed(self) -> bool:
        """Never bypass the supervisor upload gate in production."""
        return self.APP_ENV != "production" and self.ALLOW_UPLOAD_WITHOUT_SUPERVISOR


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
