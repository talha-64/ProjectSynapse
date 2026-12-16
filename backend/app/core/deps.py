from __future__ import annotations

from fastapi import Depends, Header, HTTPException

from app.core.config import Settings, get_settings
from app.services.dna_extractor import ProposalDNAExtractor, build_dna_extractor
from app.services.document_parser import DocumentParser
from app.services.storage import ObjectStorageService, S3ObjectStorageService


def get_current_tenant_id(
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
    settings: Settings = Depends(get_settings),
) -> str:
    """Resolve active tenant_id for multi-tenant isolation.

    TODO(auth): Replace header fallback with verified OAuth2/JWT tenant claims and RBAC.
    """
    tenant = (x_tenant_id or settings.DEFAULT_TENANT_ID).strip()
    if not tenant:
        raise HTTPException(status_code=400, detail="Missing tenant identifier.")
    return tenant


def get_current_user_id(
    x_user_id: str | None = Header(default=None, alias="X-User-ID"),
    settings: Settings = Depends(get_settings),
) -> str:
    """Resolve active user_id for audit trails.

    TODO(auth): Replace header fallback with verified OAuth2/JWT subject claim.
    """
    user = (x_user_id or settings.DEFAULT_USER_ID).strip()
    if not user:
        raise HTTPException(status_code=400, detail="Missing user identifier.")
    return user


def get_storage_service(
    settings: Settings = Depends(get_settings),
) -> ObjectStorageService:
    """Return configured S3/MinIO object storage service."""
    return S3ObjectStorageService.from_settings(settings)


def get_document_parser() -> DocumentParser:
    """Return DocumentParser instance."""
    return DocumentParser()


def get_dna_extractor(
    settings: Settings = Depends(get_settings),
) -> ProposalDNAExtractor:
    """Return configured ProposalDNAExtractor (mock or LLM provider)."""
    return build_dna_extractor(settings)
