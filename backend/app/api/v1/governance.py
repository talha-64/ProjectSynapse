from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import (
    WorkspaceContext,
    require_convener_or_admin,
    require_permission,
    require_roles,
)
from app.db.session import get_db
from app.models.auth import WorkspaceRole
from app.schemas.governance import (
    AssignSupervisorRequest,
    CohortIdSeriesResponse,
    CohortIdSeriesUpsertRequest,
    GovernanceOverviewResponse,
    GovernanceStudentItem,
    GovernanceTeamItem,
    ProvisionStaffRequest,
    ProvisionStaffResponse,
    StaffAccountResponse,
    StaffListResponse,
    UpdateConvenerFlagRequest,
    UpdateStudentRegistrationIdRequest,
)
from app.services.governance_service import GovernanceError, GovernanceService

router = APIRouter(tags=["governance"])


@router.get("/workspaces/current/staff", response_model=StaffListResponse)
def list_workspace_staff(
    ctx: WorkspaceContext = Depends(require_permission("provision_staff")),
    db: Session = Depends(get_db),
) -> StaffListResponse:
    """List Supervisor and Faculty Evaluator accounts in the active tenant (Tenant Admin only)."""
    items = GovernanceService.list_staff(db, ctx.workspace.id)
    return StaffListResponse(items=items, total=len(items))


@router.post(
    "/workspaces/current/staff",
    response_model=ProvisionStaffResponse,
    status_code=status.HTTP_201_CREATED,
)
def provision_workspace_staff(
    payload: ProvisionStaffRequest,
    ctx: WorkspaceContext = Depends(require_permission("provision_staff")),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ProvisionStaffResponse:
    """Provision a Supervisor or Faculty Evaluator with one-time temporary credentials."""
    try:
        return GovernanceService.provision_staff(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            payload=payload,
            settings=settings,
        )
    except GovernanceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.patch(
    "/workspaces/current/staff/{user_id}/convener",
    response_model=StaffAccountResponse,
)
def update_staff_convener_flag(
    user_id: str,
    payload: UpdateConvenerFlagRequest,
    ctx: WorkspaceContext = Depends(require_permission("provision_staff")),
    db: Session = Depends(get_db),
) -> StaffAccountResponse:
    """Grant or revoke the is_convener flag on a Faculty Evaluator (Tenant Admin only)."""
    try:
        return GovernanceService.update_convener_flag(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            target_user_id=user_id,
            is_convener=payload.is_convener,
        )
    except GovernanceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get("/governance/overview", response_model=GovernanceOverviewResponse)
@router.get("/governance/roster", response_model=GovernanceOverviewResponse)
def get_governance_overview(
    ctx: WorkspaceContext = Depends(
        require_roles(WorkspaceRole.FACULTY_EVALUATOR, WorkspaceRole.TENANT_ADMIN)
    ),
    db: Session = Depends(get_db),
) -> GovernanceOverviewResponse:
    """Read-only for non-convener evaluators; editable for Convener & Tenant Admin."""
    return GovernanceService.get_governance_overview(
        db,
        workspace=ctx.workspace,
        active_role=ctx.role,
        is_convener=ctx.is_convener,
    )


@router.patch(
    "/governance/teams/{team_id}/supervisor",
    response_model=GovernanceTeamItem,
)
def assign_team_supervisor(
    team_id: str,
    payload: AssignSupervisorRequest,
    ctx: WorkspaceContext = Depends(require_convener_or_admin),
    db: Session = Depends(get_db),
) -> GovernanceTeamItem:
    """Assign or reassign a Supervisor to a team (FYP Convener or Tenant Admin only)."""
    try:
        return GovernanceService.assign_team_supervisor(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            team_id=team_id,
            supervisor_user_id=payload.supervisor_user_id,
        )
    except GovernanceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.get(
    "/governance/id-series",
    response_model=list[CohortIdSeriesResponse],
)
def list_cohort_id_series(
    ctx: WorkspaceContext = Depends(
        require_roles(WorkspaceRole.FACULTY_EVALUATOR, WorkspaceRole.TENANT_ADMIN)
    ),
    db: Session = Depends(get_db),
) -> list[CohortIdSeriesResponse]:
    """List configured Cohort ID Series for the active workspace (Evaluator/Admin read)."""
    return GovernanceService.list_id_series(db, ctx.workspace.id)


@router.put(
    "/governance/id-series",
    response_model=CohortIdSeriesResponse,
)
def upsert_cohort_id_series(
    payload: CohortIdSeriesUpsertRequest,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.FACULTY_EVALUATOR)),
    db: Session = Depends(get_db),
) -> CohortIdSeriesResponse:
    """Create or update a Cohort ID Series (Faculty Evaluator sole writer; 403 for others)."""
    try:
        return GovernanceService.upsert_id_series(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            payload=payload,
        )
    except GovernanceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.patch(
    "/governance/students/{user_id}/registration-id",
    response_model=GovernanceStudentItem,
)
def update_student_registration_id(
    user_id: str,
    payload: UpdateStudentRegistrationIdRequest,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.FACULTY_EVALUATOR)),
    db: Session = Depends(get_db),
) -> GovernanceStudentItem:
    """Assign or edit a workspace-unique Student Registration ID (Faculty Evaluator sole writer)."""
    try:
        return GovernanceService.update_student_registration_id(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            student_user_id=user_id,
            registration_id=payload.registration_id,
        )
    except GovernanceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/governance/students/{user_id}/registration-id/auto-assign",
    response_model=GovernanceStudentItem,
)
def auto_assign_student_registration_id(
    user_id: str,
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.FACULTY_EVALUATOR)),
    db: Session = Depends(get_db),
) -> GovernanceStudentItem:
    """Allocate the next unused Cohort ID Series value to a student (Faculty Evaluator only)."""
    try:
        return GovernanceService.auto_assign_student_registration_id(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            student_user_id=user_id,
        )
    except GovernanceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
