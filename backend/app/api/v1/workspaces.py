from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import (
    WorkspaceContext,
    get_current_user,
    get_current_workspace_context,
    require_permission,
)
from app.db.session import get_db
from app.models.auth import User
from app.schemas.auth import WorkspaceSummaryLite
from app.schemas.workspace import (
    TenantSettingsUpdateRequest,
    WorkspaceListResponse,
    WorkspaceRBACResponse,
    WorkspaceSwitchResponse,
)
from app.services.workspace_service import WorkspaceAccessError, WorkspaceService

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("", response_model=WorkspaceListResponse)
def list_workspaces(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceListResponse:
    """List all workspaces the authenticated user belongs to, with roles and proposal counts."""
    items = WorkspaceService.list_user_workspaces(db, user.id)
    return WorkspaceListResponse(items=items, total=len(items))


@router.post("/{workspace_id}/switch", response_model=WorkspaceSwitchResponse)
def switch_workspace(
    workspace_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkspaceSwitchResponse:
    """Switch active tenant workspace and mint a workspace-scoped access token."""
    try:
        return WorkspaceService.switch_workspace(
            db,
            user=user,
            workspace_id=workspace_id,
            settings=settings,
        )
    except WorkspaceAccessError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc


@router.get("/current", response_model=WorkspaceSummaryLite)
def get_current_workspace(
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkspaceSummaryLite:
    """Return active workspace metadata and caller's assigned role."""
    rbac = WorkspaceService.build_rbac_response(
        db,
        workspace=ctx.workspace,
        role=ctx.role,
        is_convener=ctx.is_convener,
        allow_upload_without_supervisor=settings.is_supervisor_upload_gate_bypassed,
    )
    return rbac.workspace


@router.get("/current/rbac", response_model=WorkspaceRBACResponse)
def get_current_workspace_rbac(
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> WorkspaceRBACResponse:
    """Return canonical 7-row role permissions matrix and tenant configuration."""
    return WorkspaceService.build_rbac_response(
        db,
        workspace=ctx.workspace,
        role=ctx.role,
        is_convener=ctx.is_convener,
        allow_upload_without_supervisor=settings.is_supervisor_upload_gate_bypassed,
    )


@router.patch("/current/settings", response_model=WorkspaceRBACResponse)
def update_current_workspace_settings(
    payload: TenantSettingsUpdateRequest,
    ctx: WorkspaceContext = Depends(require_permission("manage_roles_and_settings")),
    db: Session = Depends(get_db),
) -> WorkspaceRBACResponse:
    """Update tenant configuration (Tenant Admin only)."""
    try:
        return WorkspaceService.update_tenant_settings(
            db,
            workspace=ctx.workspace,
            role=ctx.role,
            payload=payload,
            actor=ctx.user,
        )
    except WorkspaceAccessError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)
        ) from exc
