from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import WorkspaceContext, require_roles
from app.db.session import get_db
from app.models.auth import WorkspaceRole
from app.schemas.team import (
    AssignedRosterResponse,
    MyTeamOverviewResponse,
    TeamCreateRequest,
    TeamJoinCodeToggleRequest,
    TeamJoinRequest,
    TeamResponse,
)
from app.services.team_service import TeamError, TeamService

router = APIRouter(prefix="/teams", tags=["teams"])


@router.get("/my", response_model=MyTeamOverviewResponse)
def get_my_team(
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.STUDENT_SUBMITTER)),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> MyTeamOverviewResponse:
    """Return the signed-in student's active workspace team and join-code details."""
    return TeamService.get_my_overview(
        db,
        workspace=ctx.workspace,
        user=ctx.user,
        allow_upload_without_supervisor=settings.is_supervisor_upload_gate_bypassed,
    )


@router.get("/assigned", response_model=AssignedRosterResponse)
def get_assigned_teams_and_students(
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.SUPERVISOR)),
    db: Session = Depends(get_db),
) -> AssignedRosterResponse:
    """Return ONLY teams assigned to the signed-in Supervisor and their individual students."""
    return TeamService.get_supervisor_assigned_roster(
        db, workspace=ctx.workspace, supervisor_user=ctx.user
    )


@router.get("/assigned/{team_id}", response_model=TeamResponse)
def get_assigned_team_detail(
    team_id: str,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.SUPERVISOR)),
    db: Session = Depends(get_db),
) -> TeamResponse:
    """Inspect a single team assigned to the current Supervisor (404 if unassigned)."""
    try:
        return TeamService.get_supervisor_assigned_team(
            db, workspace=ctx.workspace, supervisor_user=ctx.user, team_id=team_id
        )
    except TeamError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc


@router.post("", response_model=TeamResponse, status_code=status.HTTP_201_CREATED)
def create_team(
    payload: TeamCreateRequest,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.STUDENT_SUBMITTER)),
    db: Session = Depends(get_db),
) -> TeamResponse:
    """Create a new student-owned team with an auto-generated workspace-unique join code."""
    try:
        return TeamService.create_team(
            db, workspace=ctx.workspace, user=ctx.user, payload=payload
        )
    except TeamError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc


@router.post("/join", response_model=TeamResponse)
def join_team_by_code(
    payload: TeamJoinRequest,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.STUDENT_SUBMITTER)),
    db: Session = Depends(get_db),
) -> TeamResponse:
    """Join an active workspace team atomically using its join code."""
    try:
        return TeamService.join_team_by_code(
            db,
            workspace=ctx.workspace,
            user=ctx.user,
            raw_join_code=payload.join_code,
        )
    except TeamError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc


@router.post("/{team_id}/join-code/rotate", response_model=TeamResponse)
def rotate_team_join_code(
    team_id: str,
    ctx: WorkspaceContext = Depends(
        require_roles(WorkspaceRole.STUDENT_SUBMITTER, WorkspaceRole.TENANT_ADMIN)
    ),
    db: Session = Depends(get_db),
) -> TeamResponse:
    """Rotate a team's join code (team lead or Tenant Admin only)."""
    try:
        return TeamService.rotate_join_code(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            actor_role=ctx.role,
            team_id=team_id,
        )
    except TeamError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc


@router.patch("/{team_id}/join-code", response_model=TeamResponse)
def toggle_team_join_code(
    team_id: str,
    payload: TeamJoinCodeToggleRequest,
    ctx: WorkspaceContext = Depends(
        require_roles(WorkspaceRole.STUDENT_SUBMITTER, WorkspaceRole.TENANT_ADMIN)
    ),
    db: Session = Depends(get_db),
) -> TeamResponse:
    """Enable or disable joining via code for a team (team lead or Tenant Admin only)."""
    try:
        return TeamService.set_join_code_enabled(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            actor_role=ctx.role,
            team_id=team_id,
            enabled=payload.enabled,
        )
    except TeamError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
