from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.auth import WorkspaceRole


class RegisterRequest(BaseModel):
    """Public student-only account registration request (Figma 19:7).

    No role toggle and no self-typed registration_id: all public signups become
    `student_submitter` with `registration_id = None` and `must_change_password = False`.
    """

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=12, max_length=128)


class LoginRequest(BaseModel):
    """Email + password login request; role is resolved server-side."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class FirstLoginPasswordChangeRequest(BaseModel):
    """Forced first-login password change for newly provisioned staff (Figma 105:1539)."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=12, max_length=128)


class RefreshRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(..., min_length=16, max_length=256)
    workspace_id: str | None = None


class LogoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    refresh_token: str = Field(..., min_length=16, max_length=256)


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: EmailStr


class PasswordResetRequestResponse(BaseModel):
    message: str


class PasswordResetConfirmRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(..., min_length=16, max_length=256)
    new_password: str = Field(..., min_length=12, max_length=128)


class PasswordResetConfirmResponse(BaseModel):
    message: str


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    full_name: str
    registration_id: str | None = None
    is_active: bool
    must_change_password: bool = False
    created_at: datetime


class WorkspaceSummaryLite(BaseModel):
    id: str
    slug: str
    name: str
    description: str
    role: WorkspaceRole
    is_convener: bool = False
    registration_id: str | None = None
    proposal_count: int
    isolation_enforced: bool
    max_upload_size_mb: int
    min_similarity_score_pct: int
    min_team_size: int = 2
    max_team_size: int = 4
    active_fyp_tenure: str = "Fall 2026"
    allow_upload_without_supervisor: bool = False


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserProfileResponse
    workspaces: list[WorkspaceSummaryLite]
    active_workspace: WorkspaceSummaryLite | None = None
    active_role: WorkspaceRole | None = None
    is_convener: bool = False


class MeResponse(BaseModel):
    user: UserProfileResponse
    workspaces: list[WorkspaceSummaryLite]
    active_workspace: WorkspaceSummaryLite | None = None
    active_role: WorkspaceRole | None = None
    is_convener: bool = False
