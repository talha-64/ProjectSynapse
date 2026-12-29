from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models.auth import WorkspaceRole
from app.models.team import TeamStatus

ProvisionableStaffRole = Literal["supervisor", "faculty_evaluator"]


class ProvisionStaffRequest(BaseModel):
    """Admin request to provision a Supervisor or Faculty Evaluator (Figma 109:1759)."""

    model_config = ConfigDict(extra="forbid")

    full_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    role: ProvisionableStaffRole
    is_convener: bool = False

    @model_validator(mode="after")
    def validate_convener_role(self) -> ProvisionStaffRequest:
        if self.is_convener and self.role != "faculty_evaluator":
            raise ValueError(
                "The is_convener capability can only be granted to faculty_evaluator accounts."
            )
        return self


class UpdateConvenerFlagRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    is_convener: bool


class StaffAccountResponse(BaseModel):
    user_id: str
    full_name: str
    email: str
    role: WorkspaceRole
    is_convener: bool
    invite_status: str
    credentials_status: str
    must_change_password: bool
    created_at: datetime


class ProvisionStaffResponse(BaseModel):
    staff: StaffAccountResponse
    temporary_password: str


class StaffListResponse(BaseModel):
    items: list[StaffAccountResponse]
    total: int


class AssignSupervisorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    supervisor_user_id: str | None = None


class UpdateStudentRegistrationIdRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    registration_id: str | None = Field(default=None, max_length=64)


class GovernanceTeamItem(BaseModel):
    id: str
    team_name: str
    cohort: str
    lead_name: str | None = None
    status: TeamStatus
    member_count: int
    max_team_size: int = 4
    join_code: str = ""
    join_code_enabled: bool = True
    supervisor_user_id: str | None = None
    supervisor_name: str | None = None


class GovernanceSupervisorOption(BaseModel):
    user_id: str
    full_name: str
    email: str


class GovernanceStudentItem(BaseModel):
    user_id: str
    full_name: str
    email: str
    registration_id: str | None = None
    team_id: str | None = None
    team_name: str | None = None
    team_status: TeamStatus | None = None
    role_in_team: str | None = None
    supervisor_user_id: str | None = None
    supervisor_name: str | None = None


class GovernanceOverviewResponse(BaseModel):
    can_edit: bool
    active_role: WorkspaceRole
    is_convener: bool
    teams: list[GovernanceTeamItem]
    supervisors: list[GovernanceSupervisorOption]
    students: list[GovernanceStudentItem]
