from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.security import generate_temporary_password, hash_password
from app.models.audit import AuditEvent
from app.models.auth import User, Workspace, WorkspaceMembership, WorkspaceRole
from app.models.team import Team, TeamInviteStatus
from app.schemas.governance import (
    GovernanceOverviewResponse,
    GovernanceStudentItem,
    GovernanceSupervisorOption,
    GovernanceTeamItem,
    ProvisionStaffRequest,
    ProvisionStaffResponse,
    StaffAccountResponse,
)
from app.services.team_service import TeamService

logger = logging.getLogger(__name__)


class GovernanceError(ValueError):
    """Raised when staff provisioning or convener governance fails validation."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class GovernanceService:
    """Admin staff provisioning and Convener/Admin team & Registration ID governance."""

    @staticmethod
    def _to_staff_response(membership: WorkspaceMembership) -> StaffAccountResponse:
        user = membership.user
        return StaffAccountResponse(
            user_id=user.id,
            full_name=user.full_name,
            email=user.email,
            role=membership.role,
            is_convener=bool(
                membership.role == WorkspaceRole.FACULTY_EVALUATOR
                and membership.is_convener
            ),
            invite_status=membership.invite_status,
            credentials_status=membership.credentials_status,
            must_change_password=user.must_change_password,
            created_at=membership.created_at,
        )

    @classmethod
    def list_staff(cls, db: Session, workspace_id: str) -> list[StaffAccountResponse]:
        stmt = (
            select(WorkspaceMembership)
            .options(joinedload(WorkspaceMembership.user))
            .where(
                WorkspaceMembership.workspace_id == workspace_id,
                WorkspaceMembership.role.in_(
                    [WorkspaceRole.SUPERVISOR, WorkspaceRole.FACULTY_EVALUATOR]
                ),
            )
            .order_by(WorkspaceMembership.created_at.asc())
        )
        rows = list(db.execute(stmt).scalars().all())
        return [cls._to_staff_response(m) for m in rows if m.user is not None]

    @classmethod
    def provision_staff(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        payload: ProvisionStaffRequest,
        settings: Settings,
    ) -> ProvisionStaffResponse:
        role = WorkspaceRole(payload.role)
        if payload.is_convener and role != WorkspaceRole.FACULTY_EVALUATOR:
            raise GovernanceError(
                "Only Faculty Evaluator accounts can hold the is_convener flag.",
                status_code=422,
            )

        normalized_email = payload.email.strip().lower()
        existing_user = db.execute(
            select(User).where(User.email == normalized_email)
        ).scalar_one_or_none()
        if existing_user is not None:
            existing_mem = db.execute(
                select(WorkspaceMembership).where(
                    WorkspaceMembership.workspace_id == workspace.id,
                    WorkspaceMembership.user_id == existing_user.id,
                )
            ).scalar_one_or_none()
            if existing_mem is not None:
                raise GovernanceError(
                    "A user with this email already belongs to this workspace.",
                    status_code=409,
                )

        temp_password = generate_temporary_password()
        if existing_user is None:
            user = User(
                email=normalized_email,
                full_name=payload.full_name.strip(),
                registration_id=None,
                password_hash=hash_password(temp_password),
                is_active=True,
                must_change_password=True,
            )
            db.add(user)
            db.flush()
        else:
            user = existing_user
            user.password_hash = hash_password(temp_password)
            user.must_change_password = True
            db.add(user)
            db.flush()

        membership = WorkspaceMembership(
            user_id=user.id,
            workspace_id=workspace.id,
            role=role,
            is_convener=payload.is_convener,
            registration_id=None,
            invite_status="invited",
            credentials_status="temporary_issued",
        )
        db.add(membership)
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="staff_provisioned",
                target_type="user",
                target_id=user.id,
                metadata_json={
                    "email": user.email,
                    "role": role.value,
                    "is_convener": payload.is_convener,
                },
            )
        )
        db.commit()
        db.refresh(membership)
        membership.user = user

        # Hygiene guardrail: only log temporary credentials in development mode.
        if settings.APP_ENV == "development":
            logger.info(
                "DEV staff provisioned (%s, role=%s, convener=%s)",
                user.email,
                role.value,
                payload.is_convener,
            )

        return ProvisionStaffResponse(
            staff=cls._to_staff_response(membership),
            temporary_password=temp_password,
        )

    @classmethod
    def update_convener_flag(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        target_user_id: str,
        is_convener: bool,
    ) -> StaffAccountResponse:
        membership = (
            db.execute(
                select(WorkspaceMembership)
                .options(joinedload(WorkspaceMembership.user))
                .where(
                    WorkspaceMembership.workspace_id == workspace.id,
                    WorkspaceMembership.user_id == target_user_id,
                )
            )
            .scalar_one_or_none()
        )
        if membership is None or membership.user is None:
            raise GovernanceError("Staff account not found in this workspace.", status_code=404)
        if membership.role != WorkspaceRole.FACULTY_EVALUATOR:
            raise GovernanceError(
                "The is_convener flag is only permitted on faculty_evaluator accounts.",
                status_code=422,
            )

        membership.is_convener = is_convener
        db.add(membership)
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="convener_updated",
                target_type="workspace_membership",
                target_id=membership.id,
                metadata_json={
                    "target_user_id": target_user_id,
                    "is_convener": is_convener,
                },
            )
        )
        db.commit()
        db.refresh(membership)
        return cls._to_staff_response(membership)

    @classmethod
    def get_governance_overview(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        active_role: WorkspaceRole,
        is_convener: bool,
    ) -> GovernanceOverviewResponse:
        can_edit = active_role == WorkspaceRole.TENANT_ADMIN or (
            active_role == WorkspaceRole.FACULTY_EVALUATOR and is_convener
        )

        # Load workspace teams
        teams = list(
            db.execute(
                select(Team)
                .options(joinedload(Team.members))
                .where(Team.workspace_id == workspace.id)
                .order_by(Team.created_at.desc())
            )
            .unique()
            .scalars()
            .all()
        )

        # Load workspace supervisors
        sup_memberships = list(
            db.execute(
                select(WorkspaceMembership)
                .options(joinedload(WorkspaceMembership.user))
                .where(
                    WorkspaceMembership.workspace_id == workspace.id,
                    WorkspaceMembership.role == WorkspaceRole.SUPERVISOR,
                )
            )
            .scalars()
            .all()
        )
        sup_by_id = {m.user.id: m.user for m in sup_memberships if m.user}

        # Load workspace students
        student_memberships = list(
            db.execute(
                select(WorkspaceMembership)
                .options(joinedload(WorkspaceMembership.user))
                .where(
                    WorkspaceMembership.workspace_id == workspace.id,
                    WorkspaceMembership.role == WorkspaceRole.STUDENT_SUBMITTER,
                )
                .order_by(WorkspaceMembership.created_at.asc())
            )
            .scalars()
            .all()
        )

        # Map accepted student user_id -> (team, role_in_team) and load leads
        lead_ids = {t.lead_user_id for t in teams}
        leads_by_id = (
            {
                u.id: u.full_name
                for u in db.execute(select(User).where(User.id.in_(lead_ids))).scalars().all()
            }
            if lead_ids
            else {}
        )

        team_info_by_user: dict[str, tuple[Team, str]] = {}
        for t in teams:
            for m in t.members:
                if m.user_id and m.invite_status == TeamInviteStatus.ACCEPTED:
                    team_info_by_user[m.user_id] = (t, m.role_in_team.value)

        team_items = [
            GovernanceTeamItem(
                id=t.id,
                team_name=t.team_name,
                cohort=t.cohort,
                lead_name=leads_by_id.get(t.lead_user_id),
                status=t.status,
                member_count=sum(
                    1 for m in t.members if m.invite_status == TeamInviteStatus.ACCEPTED
                ),
                max_team_size=workspace.max_team_size,
                join_code=t.join_code,
                join_code_enabled=t.join_code_enabled,
                supervisor_user_id=t.supervisor_user_id,
                supervisor_name=(
                    sup_by_id[t.supervisor_user_id].full_name
                    if t.supervisor_user_id and t.supervisor_user_id in sup_by_id
                    else None
                ),
            )
            for t in teams
        ]

        supervisor_options = [
            GovernanceSupervisorOption(
                user_id=u.id, full_name=u.full_name, email=u.email
            )
            for u in sup_by_id.values()
        ]

        student_items = []
        for m in student_memberships:
            if m.user is None:
                continue
            team_entry = team_info_by_user.get(m.user.id)
            t_obj = team_entry[0] if team_entry else None
            role_in_team = team_entry[1] if team_entry else None
            sup_uid = t_obj.supervisor_user_id if t_obj else None
            sup_name = (
                sup_by_id[sup_uid].full_name
                if sup_uid and sup_uid in sup_by_id
                else None
            )
            student_items.append(
                GovernanceStudentItem(
                    user_id=m.user.id,
                    full_name=m.user.full_name,
                    email=m.user.email,
                    registration_id=m.registration_id,
                    team_id=t_obj.id if t_obj else None,
                    team_name=t_obj.team_name if t_obj else None,
                    team_status=t_obj.status if t_obj else None,
                    role_in_team=role_in_team,
                    supervisor_user_id=sup_uid,
                    supervisor_name=sup_name,
                )
            )

        return GovernanceOverviewResponse(
            can_edit=can_edit,
            active_role=active_role,
            is_convener=is_convener,
            teams=team_items,
            supervisors=supervisor_options,
            students=student_items,
        )

    @classmethod
    def assign_team_supervisor(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        team_id: str,
        supervisor_user_id: str | None,
    ) -> GovernanceTeamItem:
        team = (
            db.execute(
                select(Team)
                .options(joinedload(Team.members))
                .where(Team.id == team_id, Team.workspace_id == workspace.id)
            )
            .unique()
            .scalar_one_or_none()
        )
        if team is None:
            raise GovernanceError("Team not found in this workspace.", status_code=404)

        sup_name: str | None = None
        if supervisor_user_id is not None:
            sup_mem = (
                db.execute(
                    select(WorkspaceMembership)
                    .options(joinedload(WorkspaceMembership.user))
                    .where(
                        WorkspaceMembership.workspace_id == workspace.id,
                        WorkspaceMembership.user_id == supervisor_user_id,
                        WorkspaceMembership.role == WorkspaceRole.SUPERVISOR,
                    )
                )
                .scalar_one_or_none()
            )
            if sup_mem is None or sup_mem.user is None:
                raise GovernanceError(
                    "Selected user is not a Supervisor in this workspace.",
                    status_code=400,
                )
            sup_name = sup_mem.user.full_name

        team.supervisor_user_id = supervisor_user_id
        TeamService.recalculate_team_status(db, team, workspace)
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="supervisor_assigned",
                target_type="team",
                target_id=team.id,
                metadata_json={
                    "team_name": team.team_name,
                    "supervisor_user_id": supervisor_user_id,
                    "new_status": team.status.value,
                },
            )
        )
        db.commit()
        db.refresh(team)

        lead_user = db.execute(
            select(User).where(User.id == team.lead_user_id)
        ).scalar_one_or_none()
        return GovernanceTeamItem(
            id=team.id,
            team_name=team.team_name,
            cohort=team.cohort,
            lead_name=lead_user.full_name if lead_user else None,
            status=team.status,
            member_count=sum(
                1 for m in team.members if m.invite_status == TeamInviteStatus.ACCEPTED
            ),
            max_team_size=workspace.max_team_size,
            join_code=team.join_code,
            join_code_enabled=team.join_code_enabled,
            supervisor_user_id=team.supervisor_user_id,
            supervisor_name=sup_name,
        )

    @classmethod
    def update_student_registration_id(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        student_user_id: str,
        registration_id: str | None,
    ) -> GovernanceStudentItem:
        membership = (
            db.execute(
                select(WorkspaceMembership)
                .options(joinedload(WorkspaceMembership.user))
                .where(
                    WorkspaceMembership.workspace_id == workspace.id,
                    WorkspaceMembership.user_id == student_user_id,
                    WorkspaceMembership.role == WorkspaceRole.STUDENT_SUBMITTER,
                )
            )
            .scalar_one_or_none()
        )
        if membership is None or membership.user is None:
            raise GovernanceError(
                "Student Submitter not found in this workspace.", status_code=404
            )

        cleaned = registration_id.strip().upper() if registration_id else None
        if cleaned == "":
            cleaned = None

        if cleaned is not None:
            duplicate = db.execute(
                select(WorkspaceMembership).where(
                    WorkspaceMembership.workspace_id == workspace.id,
                    WorkspaceMembership.registration_id == cleaned,
                    WorkspaceMembership.user_id != student_user_id,
                )
            ).scalar_one_or_none()
            if duplicate is not None:
                raise GovernanceError(
                    f"Registration ID '{cleaned}' is already assigned in this workspace.",
                    status_code=409,
                )

        membership.registration_id = cleaned
        membership.user.registration_id = cleaned
        db.add(membership)
        db.add(membership.user)
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="registration_id_updated",
                target_type="user",
                target_id=student_user_id,
                metadata_json={"registration_id": cleaned},
            )
        )
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise GovernanceError(
                f"Registration ID '{cleaned}' is already assigned in this workspace.",
                status_code=409,
            ) from exc

        active_team = TeamService.get_user_active_team(db, workspace.id, student_user_id)
        sup_name = None
        if active_team and active_team.supervisor_user_id:
            sup_user = db.execute(
                select(User).where(User.id == active_team.supervisor_user_id)
            ).scalar_one_or_none()
            sup_name = sup_user.full_name if sup_user else None
        member_row = (
            next((m for m in active_team.members if m.user_id == student_user_id), None)
            if active_team
            else None
        )
        return GovernanceStudentItem(
            user_id=membership.user.id,
            full_name=membership.user.full_name,
            email=membership.user.email,
            registration_id=membership.registration_id,
            team_id=active_team.id if active_team else None,
            team_name=active_team.team_name if active_team else None,
            team_status=active_team.status if active_team else None,
            role_in_team=member_row.role_in_team.value if member_row else None,
            supervisor_user_id=active_team.supervisor_user_id if active_team else None,
            supervisor_name=sup_name,
        )
