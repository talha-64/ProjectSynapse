from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.security import generate_temporary_password, hash_password
from app.models.audit import AuditEvent
from app.models.auth import (
    CohortIdSeries,
    User,
    Workspace,
    WorkspaceMembership,
    WorkspaceRole,
)
from app.models.team import Team, TeamInviteStatus
from app.schemas.governance import (
    CohortIdSeriesResponse,
    CohortIdSeriesUpsertRequest,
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
                group_number=t.group_number,
                group_label=f"Group {t.group_number}",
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
                    team_group_number=t_obj.group_number if t_obj else None,
                    team_group_label=f"Group {t_obj.group_number}" if t_obj else None,
                    team_status=t_obj.status if t_obj else None,
                    role_in_team=role_in_team,
                    supervisor_user_id=sup_uid,
                    supervisor_name=sup_name,
                )
            )

        active_series = db.execute(
            select(CohortIdSeries).where(
                CohortIdSeries.workspace_id == workspace.id,
                CohortIdSeries.cohort == workspace.active_fyp_tenure,
            )
        ).scalar_one_or_none()

        return GovernanceOverviewResponse(
            can_edit=can_edit,
            can_manage_ids=(active_role == WorkspaceRole.FACULTY_EVALUATOR),
            active_role=active_role,
            is_convener=is_convener,
            active_fyp_tenure=workspace.active_fyp_tenure,
            active_id_series=(
                cls._serialize_id_series(active_series) if active_series else None
            ),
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
            group_number=team.group_number,
            group_label=f"Group {team.group_number}",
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
                action="id_assigned",
                target_type="user",
                target_id=student_user_id,
                metadata_json={"registration_id": cleaned, "source": "manual"},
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
            team_group_number=active_team.group_number if active_team else None,
            team_group_label=f"Group {active_team.group_number}" if active_team else None,
            team_status=active_team.status if active_team else None,
            role_in_team=member_row.role_in_team.value if member_row else None,
            supervisor_user_id=active_team.supervisor_user_id if active_team else None,
            supervisor_name=sup_name,
        )

    @staticmethod
    def format_cohort_id(prefix: str, sequence: int, zero_pad_width: int) -> str:
        num_str = str(sequence).zfill(zero_pad_width) if zero_pad_width > 0 else str(sequence)
        return f"{prefix}{num_str}"

    @classmethod
    def _serialize_id_series(cls, series: CohortIdSeries) -> CohortIdSeriesResponse:
        return CohortIdSeriesResponse(
            id=series.id,
            workspace_id=series.workspace_id,
            cohort=series.cohort,
            prefix=series.prefix,
            next_sequence=series.next_sequence,
            zero_pad_width=series.zero_pad_width,
            auto_assign_enabled=series.auto_assign_enabled,
            next_preview=cls.format_cohort_id(
                series.prefix, series.next_sequence, series.zero_pad_width
            ),
            updated_at=series.updated_at,
        )

    @classmethod
    def list_id_series(
        cls, db: Session, workspace_id: str
    ) -> list[CohortIdSeriesResponse]:
        rows = (
            db.execute(
                select(CohortIdSeries)
                .where(CohortIdSeries.workspace_id == workspace_id)
                .order_by(CohortIdSeries.updated_at.desc())
            )
            .scalars()
            .all()
        )
        return [cls._serialize_id_series(row) for row in rows]

    @classmethod
    def upsert_id_series(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        payload: CohortIdSeriesUpsertRequest,
    ) -> CohortIdSeriesResponse:
        cohort = (payload.cohort or workspace.active_fyp_tenure or "Fall 2026").strip()
        series = db.execute(
            select(CohortIdSeries).where(
                CohortIdSeries.workspace_id == workspace.id,
                CohortIdSeries.cohort == cohort,
            )
        ).scalar_one_or_none()
        if series is None:
            series = CohortIdSeries(
                workspace_id=workspace.id,
                cohort=cohort,
                prefix=payload.prefix,
                next_sequence=payload.next_sequence,
                zero_pad_width=payload.zero_pad_width,
                auto_assign_enabled=payload.auto_assign_enabled,
                updated_by_user_id=actor.id,
            )
        else:
            series.prefix = payload.prefix
            series.next_sequence = payload.next_sequence
            series.zero_pad_width = payload.zero_pad_width
            series.auto_assign_enabled = payload.auto_assign_enabled
            series.updated_by_user_id = actor.id
        db.add(series)
        db.flush()
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="id_series_updated",
                target_type="cohort_id_series",
                target_id=series.id,
                metadata_json={
                    "cohort": series.cohort,
                    "prefix": series.prefix,
                    "next_sequence": series.next_sequence,
                    "zero_pad_width": series.zero_pad_width,
                    "auto_assign_enabled": series.auto_assign_enabled,
                },
            )
        )
        db.commit()
        db.refresh(series)
        return cls._serialize_id_series(series)

    @classmethod
    def allocate_next_cohort_id(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        cohort: str | None = None,
        require_auto_assign: bool = False,
    ) -> str | None:
        """Atomically allocate the next unused ID from a workspace cohort series.

        Uses `SELECT ... FOR UPDATE` on PostgreSQL and skips any IDs already taken
        by manual overrides or pre-existing memberships so collisions never occur.
        Does NOT commit (caller owns transaction boundary).
        """
        target_cohort = (cohort or workspace.active_fyp_tenure or "Fall 2026").strip()
        stmt = select(CohortIdSeries).where(
            CohortIdSeries.workspace_id == workspace.id,
            CohortIdSeries.cohort == target_cohort,
        )
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update()

        series = db.execute(stmt).scalar_one_or_none()
        if series is None:
            return None
        if require_auto_assign and not series.auto_assign_enabled:
            return None

        seq = max(1, int(series.next_sequence))
        for _ in range(1000):
            candidate = cls.format_cohort_id(series.prefix, seq, series.zero_pad_width)
            taken = db.execute(
                select(WorkspaceMembership.id).where(
                    WorkspaceMembership.workspace_id == workspace.id,
                    WorkspaceMembership.registration_id == candidate,
                )
            ).scalar_one_or_none()
            if taken is None:
                series.next_sequence = seq + 1
                db.add(series)
                db.flush()
                return candidate
            seq += 1

        raise GovernanceError(
            "Unable to allocate a unique Registration ID from the configured series.",
            status_code=409,
        )

    @classmethod
    def auto_assign_student_registration_id(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        student_user_id: str,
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
        allocated = cls.allocate_next_cohort_id(
            db,
            workspace=workspace,
            cohort=workspace.active_fyp_tenure,
            require_auto_assign=False,
        )
        if allocated is None:
            raise GovernanceError(
                f"No Cohort ID series configured for tenure '{workspace.active_fyp_tenure}'.",
                status_code=400,
            )
        membership.registration_id = allocated
        membership.user.registration_id = allocated
        db.add(membership)
        db.add(membership.user)
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="id_assigned",
                target_type="user",
                target_id=student_user_id,
                metadata_json={
                    "registration_id": allocated,
                    "cohort": workspace.active_fyp_tenure,
                    "source": "auto_assign",
                },
            )
        )
        db.commit()
        db.refresh(membership)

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
            team_group_number=active_team.group_number if active_team else None,
            team_group_label=f"Group {active_team.group_number}" if active_team else None,
            team_status=active_team.status if active_team else None,
            role_in_team=member_row.role_in_team.value if member_row else None,
            supervisor_user_id=active_team.supervisor_user_id if active_team else None,
            supervisor_name=sup_name,
        )
