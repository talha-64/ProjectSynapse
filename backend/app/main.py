from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.auth import router as auth_router
from app.api.v1.governance import router as governance_router
from app.api.v1.graph import router as graph_router
from app.api.v1.health import router as health_router
from app.api.v1.proposals import router as proposals_router
from app.api.v1.similarity import router as similarity_router
from app.api.v1.teams import router as teams_router
from app.api.v1.workspaces import router as workspaces_router
from app.core.config import get_settings

_INSECURE_DEFAULT_SECRET = "dev-insecure-change-me-in-production-min-32-bytes"


def create_app() -> FastAPI:
    """Application factory for the ProjectSynapse FastAPI gateway."""
    settings = get_settings()
    if settings.APP_ENV == "production" and (
        not settings.JWT_SECRET_KEY
        or settings.JWT_SECRET_KEY == _INSECURE_DEFAULT_SECRET
        or len(settings.JWT_SECRET_KEY) < 32
    ):
        raise RuntimeError(
            "JWT_SECRET_KEY must be set to a strong >=32-character secret in production."
        )

    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router, prefix=settings.API_V1_PREFIX)
    app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
    app.include_router(workspaces_router, prefix=settings.API_V1_PREFIX)
    app.include_router(teams_router, prefix=settings.API_V1_PREFIX)
    app.include_router(governance_router, prefix=settings.API_V1_PREFIX)
    app.include_router(proposals_router, prefix=settings.API_V1_PREFIX)
    app.include_router(similarity_router, prefix=settings.API_V1_PREFIX)
    app.include_router(graph_router, prefix=settings.API_V1_PREFIX)
    return app


app = create_app()
