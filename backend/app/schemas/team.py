from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.team import TeamInviteStatus, TeamMemberRole, TeamStatus


class TeamCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    team_name: str = Field(..., min_length=2, max_length=160)
    # Deprecated client field: ignored server-side; workspace.active_fyp_tenure is always stamped.
    cohort: str | None = Field(default=None, max_length=64)


class TeamJoinRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    join_code: str = Field(..., min_length=4, max_length=16)


class TeamJoinCodeToggleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    enabled: bool


class TeamMemberResponse(BaseModel):
    id: str
    user_id: str | None = None
    full_name: str | None = None
    email: str
    registration_id: str | None = None
    role_in_team: TeamMemberRole
    invite_status: TeamInviteStatus
    is_current_user: bool = False


class TeamResponse(BaseModel):
    id: str
    workspace_id: str
    team_name: str
    cohort: str
    group_number: int = 1
    group_label: str = "Group 1"
    lead_user_id: str
    supervisor_user_id: str | None = None
    supervisor_name: str | None = None
    status: TeamStatus
    join_code: str
    join_code_enabled: bool
    join_code_rotated_at: datetime | None = None
    is_lead: bool = False
    accepted_member_count: int
    min_team_size: int
    max_team_size: int
    can_invite_more: bool
    upload_unlocked: bool
    members: list[TeamMemberResponse]
    created_at: datetime


class MyTeamOverviewResponse(BaseModel):
    team: TeamResponse | None = None
    min_team_size: int
    max_team_size: int
    max_upload_size_mb: int
    allow_upload_without_supervisor: bool = False
    active_fyp_tenure: str = "Fall 2026"


class AssignedStudentItem(BaseModel):
    user_id: str
    full_name: str
    email: str
    registration_id: str | None = None
    team_id: str
    team_name: str
    team_group_number: int = 1
    team_group_label: str = "Group 1"
    team_status: TeamStatus
    role_in_team: TeamMemberRole


class AssignedRosterResponse(BaseModel):
    teams: list[TeamResponse]
    students: list[AssignedStudentItem]
