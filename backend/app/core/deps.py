from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    TokenError,
    TokenPayload,
    decode_access_token,
    has_permission,
)
from app.db.session import get_db
from app.models.auth import User, Workspace, WorkspaceRole
from app.services.dna_extractor import ProposalDNAExtractor, build_dna_extractor
from app.services.document_parser import DocumentParser
from app.services.storage import ObjectStorageService, S3ObjectStorageService
from app.services.workspace_service import WorkspaceService

_bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class AuthIdentity:
    """Authenticated user + decoded JWT claims (workspace may be unset prior to selection)."""

    user: User
    claims: TokenPayload


@dataclass(frozen=True)
class WorkspaceContext:
    """Verified tenant-scoped workspace execution context."""

    user: User
    workspace: Workspace
    role: WorkspaceRole
    is_convener: bool = False


def get_auth_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthIdentity:
    """Validate Bearer JWT and return the active User + TokenPayload."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = decode_access_token(credentials.credentials, settings)
    except TokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.execute(select(User).where(User.id == claims.sub)).scalar_one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or inactive.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return AuthIdentity(user=user, claims=claims)


def get_current_user(identity: AuthIdentity = Depends(get_auth_identity)) -> User:
    """Return the authenticated User."""
    return identity.user


def get_current_workspace_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    x_tenant_id: str | None = Header(default=None, alias="X-Tenant-ID"),
    x_user_id: str | None = Header(default=None, alias="X-User-ID"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkspaceContext:
    """Resolve authenticated user + verified workspace membership + canonical role.

    Blocks workspace entry when `user.must_change_password` is True.
    Dev-header fallback (`X-Tenant-ID` / `X-User-ID`) is strictly disabled unless
    BOTH `APP_ENV == "development"` AND `ALLOW_DEV_HEADER_AUTH == True`.
    """
    if credentials is not None and credentials.scheme.lower() == "bearer":
        identity = get_auth_identity(credentials=credentials, db=db, settings=settings)
        if identity.user.must_change_password:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "PASSWORD_CHANGE_REQUIRED",
                    "message": (
                        "You must change your temporary password before entering a workspace."
                    ),
                },
            )
        workspace_id = identity.claims.workspace_id
        if not workspace_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No active workspace selected. Switch to a workspace first.",
            )
        membership = WorkspaceService.get_membership(db, identity.user.id, workspace_id)
        if membership is None or membership.workspace is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not a member of this workspace.",
            )
        return WorkspaceContext(
            user=identity.user,
            workspace=membership.workspace,
            role=membership.role,
            is_convener=bool(
                membership.role == WorkspaceRole.FACULTY_EVALUATOR
                and membership.is_convener
            ),
        )

    # Strictly gated dev-only fallback (off by default).
    if (
        settings.APP_ENV == "development"
        and settings.ALLOW_DEV_HEADER_AUTH
        and x_tenant_id
    ):
        slug = x_tenant_id.strip()
        ws = db.execute(select(Workspace).where(Workspace.slug == slug)).scalar_one_or_none()
        if ws is None:
            ws = Workspace(
                slug=slug,
                name=slug,
                description="Development fallback workspace",
                max_upload_size_mb=settings.MAX_UPLOAD_SIZE_MB,
                min_similarity_score_pct=settings.DEFAULT_MIN_SIMILARITY_SCORE_PCT,
            )
            db.add(ws)
            db.commit()
            db.refresh(ws)
        dev_user_id = (x_user_id or settings.DEFAULT_USER_ID).strip()
        dev_user = User(
            id=dev_user_id,
            email=f"{dev_user_id}@dev.local",
            full_name=dev_user_id,
            password_hash="",
            is_active=True,
            must_change_password=False,
        )
        return WorkspaceContext(
            user=dev_user,
            workspace=ws,
            role=WorkspaceRole.TENANT_ADMIN,
            is_convener=False,
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def require_roles(*allowed_roles: WorkspaceRole) -> Callable[..., WorkspaceContext]:
    """FastAPI dependency enforcing that the caller holds one of `allowed_roles`."""

    def _checker(
        ctx: WorkspaceContext = Depends(get_current_workspace_context),
    ) -> WorkspaceContext:
        if ctx.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return ctx

    return _checker


def require_permission(permission: str) -> Callable[..., WorkspaceContext]:
    """FastAPI dependency enforcing a named permission from the canonical RBAC matrix."""

    def _checker(
        ctx: WorkspaceContext = Depends(get_current_workspace_context),
    ) -> WorkspaceContext:
        if not has_permission(ctx.role, permission, is_convener=ctx.is_convener):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.role.value}' is not permitted to perform '{permission}'.",
            )
        return ctx

    return _checker


def require_convener_or_admin(
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
) -> WorkspaceContext:
    """Allow only Tenant Admin or Faculty Evaluator with `is_convener=True`."""
    if not has_permission(
        ctx.role, "allocate_teams_and_edit_ids", is_convener=ctx.is_convener
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only an FYP Convener or Tenant Admin can perform this governance action.",
        )
    return ctx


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
