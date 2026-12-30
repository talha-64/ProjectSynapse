from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.models.auth import WorkspaceRole
from app.schemas.auth import WorkspaceSummaryLite


class WorkspaceListResponse(BaseModel):
    items: list[WorkspaceSummaryLite]
    total: int


class WorkspaceSwitchResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    active_workspace: WorkspaceSummaryLite
    active_role: WorkspaceRole
    is_convener: bool = False


class TenantSettingsResponse(BaseModel):
    isolation_enforced: bool
    max_upload_size_mb: int
    min_similarity_score_pct: int
    min_team_size: int = 2
    max_team_size: int = 4
    active_fyp_tenure: str = "Fall 2026"


class TenantSettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_upload_size_mb: int = Field(..., ge=1, le=200)
    min_similarity_score_pct: int = Field(..., ge=0, le=100)
    active_fyp_tenure: str | None = Field(default=None, min_length=4, max_length=32)


class RolePermissionRow(BaseModel):
    key: str
    label: str
    student_submitter: str | None
    supervisor: str | None
    faculty_evaluator: str | None
    tenant_admin: str | None


class WorkspaceRBACResponse(BaseModel):
    workspace: WorkspaceSummaryLite
    active_role: WorkspaceRole
    is_convener: bool = False
    can_manage_settings: bool
    permissions: list[RolePermissionRow]
    scope_rules: list[str]
    settings: TenantSettingsResponse
