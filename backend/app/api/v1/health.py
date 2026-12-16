from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(settings: Settings = Depends(get_settings)) -> dict[str, str]:
    """Liveness and configuration summary endpoint."""
    return {
        "status": "ok",
        "version": settings.APP_VERSION,
        "extractor_provider": settings.DNA_EXTRACTOR_PROVIDER,
    }
