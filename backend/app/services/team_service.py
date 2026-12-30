from __future__ import annotations

import re
import secrets
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.audit import AuditEvent
from app.models.auth import User, Workspace, WorkspaceMembership, WorkspaceRole
from app.models.team import (
    Team,
    TeamInviteStatus,
    TeamMember,
    TeamMemberRole,
    TeamStatus,
)
from app.schemas.team import (
    AssignedRosterResponse,
    AssignedStudentItem,
    MyTeamOverviewResponse,
    TeamCreateRequest,
    TeamMemberResponse,
    TeamResponse,
)

# Crockford-style unambiguous alphabet for newly generated join codes (excludes 0/O/1/I)
_JOIN_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_VALID_INPUT_RE = re.compile(r"^[A-Z0-9]{4,16}$")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def normalize_join_code(raw: str) -> str:
    """Normalize user-entered join code (tolerates spaces, lowercase, or missing hyphen).

    Accepts both newly generated Crockford-safe codes and seeded demo codes containing
    0/1/I/O (e.g., SYNA-2026, CLIN-2026, ACCE-2026).
    """
    cleaned = re.sub(r"[\s-]+", "", (raw or "").strip().upper())
    if not _VALID_INPUT_RE.match(cleaned):
        return (raw or "").strip().upper()
    if len(cleaned) == 8:
        return f"{cleaned[:4]}-{cleaned[4:]}"
    return cleaned


class TeamError(ValueError):
    """Raised when a team lifecycle or join-code constraint is violated."""

    def __init__(
        self, message: str, status_code: int = 400, code: str = "TEAM_ERROR"
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code


class TeamService:
    """Manages student-owned teams, workspace join codes, and lifecycle transitions."""

    @staticmethod
    def _allocate_next_group_number(
        db: Session, workspace_id: str, cohort: str
    ) -> int:
        """Allocate the next immutable sequential group number per (workspace_id, cohort).

        Locks the parent Workspace row on PostgreSQL so concurrent team creations
        within the same workspace never race on the first or subsequent group numbers.
        """
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            db.execute(
                select(Workspace.id)
                .where(Workspace.id == workspace_id)
                .with_for_update()
            ).scalar_one_or_none()
        current_max = db.execute(
            select(func.max(Team.group_number)).where(
                Team.workspace_id == workspace_id,
                Team.cohort == cohort,
            )
        ).scalar()
        return int(current_max or 0) + 1

    @staticmethod
    def generate_unique_join_code(db: Session, workspace_id: str) -> str:
        """Generate a collision-checked XXXX-XXXX join code unique within workspace_id."""
        for _ in range(32):
            chars = [secrets.choice(_JOIN_CODE_ALPHABET) for _ in range(8)]
            candidate = f"{''.join(chars[:4])}-{''.join(chars[4:])}"
            exists = db.execute(
                select(Team.id).where(
                    Team.workspace_id == workspace_id,
                    Team.join_code == candidate,
                )
            ).scalar_one_or_none()
            if exists is None:
                return candidate
        raise TeamError(
            "Unable to allocate a unique join code. Please retry.",
            status_code=503,
            code="CODE_GENERATION_FAILED",
        )

    @staticmethod
    def recalculate_team_status(
        db: Session, team: Team, workspace: Workspace
    ) -> TeamStatus:
        """Recalculate lifecycle status from member count & supervisor assignment."""
        if team.status == TeamStatus.ARCHIVED:
            return team.status

        accepted_count = sum(
            1 for m in team.members if m.invite_status == TeamInviteStatus.ACCEPTED
        )
        if team.supervisor_user_id is not None:
            team.status = TeamStatus.ACTIVE
        elif accepted_count >= workspace.min_team_size:
            team.status = TeamStatus.AWAITING_SUPERVISOR
        else:
            team.status = TeamStatus.FORMING
        db.add(team)
        return team.status

    @staticmethod
    def get_user_active_team(
        db: Session, workspace_id: str, user_id: str
    ) -> Team | None:
        stmt = (
            select(Team)
            .join(TeamMember, TeamMember.team_id == Team.id)
            .options(joinedload(Team.members))
            .where(
                Team.workspace_id == workspace_id,
                Team.status != TeamStatus.ARCHIVED,
                TeamMember.user_id == user_id,
                TeamMember.invite_status == TeamInviteStatus.ACCEPTED,
            )
        )
        return db.execute(stmt).unique().scalar_one_or_none()

    @staticmethod
    def get_user_accepted_team_ids(
        db: Session, workspace_id: str, user_id: str
    ) -> list[str]:
        stmt = select(TeamMember.team_id).where(
            TeamMember.workspace_id == workspace_id,
            TeamMember.user_id == user_id,
            TeamMember.invite_status == TeamInviteStatus.ACCEPTED,
        )
        return list(db.execute(stmt).scalars().all())

    @staticmethod
    def get_supervisor_assigned_team_ids(
        db: Session, workspace_id: str, supervisor_user_id: str
    ) -> list[str]:
        stmt = select(Team.id).where(
            Team.workspace_id == workspace_id,
            Team.supervisor_user_id == supervisor_user_id,
        )
        return list(db.execute(stmt).scalars().all())

    @classmethod
    def serialize_team(
        cls,
        db: Session,
        team: Team,
        workspace: Workspace,
        current_user_id: str | None = None,
        allow_upload_without_supervisor: bool = False,
    ) -> TeamResponse:
        user_ids = {m.user_id for m in team.members if m.user_id}
        if team.supervisor_user_id:
            user_ids.add(team.supervisor_user_id)

        users_by_id: dict[str, User] = {}
        reg_by_user_id: dict[str, str | None] = {}
        if user_ids:
            users = db.execute(select(User).where(User.id.in_(user_ids))).scalars().all()
            users_by_id = {u.id: u for u in users}
            memberships = (
                db.execute(
                    select(WorkspaceMembership).where(
                        WorkspaceMembership.workspace_id == workspace.id,
                        WorkspaceMembership.user_id.in_(user_ids),
                    )
                )
                .scalars()
                .all()
            )
            reg_by_user_id = {m.user_id: m.registration_id for m in memberships}

        accepted_members = [
            m
            for m in team.members
            if m.invite_status == TeamInviteStatus.ACCEPTED
        ]
        member_items = [
            TeamMemberResponse(
                id=m.id,
                user_id=m.user_id,
                full_name=users_by_id[m.user_id].full_name
                if m.user_id and m.user_id in users_by_id
                else None,
                email=m.invited_email,
                registration_id=reg_by_user_id.get(m.user_id) if m.user_id else None,
                role_in_team=m.role_in_team,
                invite_status=m.invite_status,
                is_current_user=bool(current_user_id and m.user_id == current_user_id),
            )
            for m in accepted_members
        ]

        supervisor_name = (
            users_by_id[team.supervisor_user_id].full_name
            if team.supervisor_user_id and team.supervisor_user_id in users_by_id
            else None
        )

        return TeamResponse(
            id=team.id,
            workspace_id=team.workspace_id,
            team_name=team.team_name,
            cohort=team.cohort,
            group_number=team.group_number,
            group_label=f"Group {team.group_number}",
            lead_user_id=team.lead_user_id,
            supervisor_user_id=team.supervisor_user_id,
            supervisor_name=supervisor_name,
            status=team.status,
            join_code=team.join_code,
            join_code_enabled=team.join_code_enabled,
            join_code_rotated_at=team.join_code_rotated_at,
            is_lead=bool(current_user_id and team.lead_user_id == current_user_id),
            accepted_member_count=len(accepted_members),
            min_team_size=workspace.min_team_size,
            max_team_size=workspace.max_team_size,
            can_invite_more=len(accepted_members) < workspace.max_team_size,
            upload_unlocked=(
                team.supervisor_user_id is not None or allow_upload_without_supervisor
            ),
            members=member_items,
            created_at=team.created_at,
        )

    @classmethod
    def get_my_overview(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        user: User,
        allow_upload_without_supervisor: bool = False,
    ) -> MyTeamOverviewResponse:
        active_team = cls.get_user_active_team(db, workspace.id, user.id)
        team_resp = (
            cls.serialize_team(
                db,
                active_team,
                workspace,
                current_user_id=user.id,
                allow_upload_without_supervisor=allow_upload_without_supervisor,
            )
            if active_team
            else None
        )
        return MyTeamOverviewResponse(
            team=team_resp,
            min_team_size=workspace.min_team_size,
            max_team_size=workspace.max_team_size,
            max_upload_size_mb=workspace.max_upload_size_mb,
            allow_upload_without_supervisor=allow_upload_without_supervisor,
            active_fyp_tenure=workspace.active_fyp_tenure,
        )

    @classmethod
    def create_team(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        user: User,
        payload: TeamCreateRequest,
    ) -> TeamResponse:
        existing = cls.get_user_active_team(db, workspace.id, user.id)
        if existing is not None:
            raise TeamError(
                "Students can belong to only one active team per workspace.",
                status_code=409,
                code="ALREADY_IN_TEAM",
            )

        now = _utcnow()
        # Authoritatively stamp workspace's admin-managed active FYP tenure; ignore client cohort.
        active_tenure = (workspace.active_fyp_tenure or "Fall 2026").strip()
        group_number = cls._allocate_next_group_number(db, workspace.id, active_tenure)
        code = cls.generate_unique_join_code(db, workspace.id)
        team = Team(
            workspace_id=workspace.id,
            team_name=payload.team_name.strip(),
            cohort=active_tenure,
            group_number=group_number,
            lead_user_id=user.id,
            supervisor_user_id=None,
            join_code=code,
            join_code_enabled=True,
            join_code_rotated_at=now,
            status=TeamStatus.FORMING,
        )
        db.add(team)
        db.flush()

        lead_member = TeamMember(
            team_id=team.id,
            workspace_id=workspace.id,
            user_id=user.id,
            invited_email=user.email.lower(),
            role_in_team=TeamMemberRole.LEAD,
            invite_status=TeamInviteStatus.ACCEPTED,
        )
        db.add(lead_member)
        db.flush()
        db.refresh(team)

        cls.recalculate_team_status(db, team, workspace)
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=user.id,
                action="team_created",
                target_type="team",
                target_id=team.id,
                metadata_json={
                    "team_name": team.team_name,
                    "cohort": team.cohort,
                    "group_number": team.group_number,
                    "group_label": f"Group {team.group_number}",
                },
            )
        )
        db.commit()
        db.refresh(team)
        return cls.serialize_team(db, team, workspace, current_user_id=user.id)

    @classmethod
    def join_team_by_code(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        user: User,
        raw_join_code: str,
    ) -> TeamResponse:
        normalized = normalize_join_code(raw_join_code)

        # Lock target team row on PostgreSQL for atomic capacity & duplicate checks
        stmt = (
            select(Team)
            .options(joinedload(Team.members))
            .where(
                Team.workspace_id == workspace.id,
                Team.join_code == normalized,
            )
        )
        if db.bind is not None and db.bind.dialect.name == "postgresql":
            stmt = stmt.with_for_update(of=Team)

        team = db.execute(stmt).unique().scalar_one_or_none()
        if team is None or team.status == TeamStatus.ARCHIVED:
            raise TeamError(
                "Invalid or archived team join code.",
                status_code=404,
                code="INVALID_JOIN_CODE",
            )

        if not team.join_code_enabled:
            raise TeamError(
                "Joining via code is currently disabled for this team.",
                status_code=409,
                code="JOIN_CODE_DISABLED",
            )

        # Single active team per student per workspace
        if cls.get_user_active_team(db, workspace.id, user.id) is not None:
            raise TeamError(
                "Students can belong to only one active team per workspace.",
                status_code=409,
                code="ALREADY_IN_TEAM",
            )

        # Duplicate membership guard for repeated/concurrent retries
        existing_row = next(
            (m for m in team.members if m.user_id == user.id),
            None,
        )
        if existing_row is not None and existing_row.invite_status == TeamInviteStatus.ACCEPTED:
            raise TeamError(
                "You are already a member of this team.",
                status_code=409,
                code="ALREADY_IN_TEAM",
            )

        accepted_count = sum(
            1 for m in team.members if m.invite_status == TeamInviteStatus.ACCEPTED
        )
        if accepted_count >= workspace.max_team_size:
            raise TeamError(
                f"Team has reached the maximum size of {workspace.max_team_size} members.",
                status_code=409,
                code="TEAM_FULL",
            )

        if existing_row is not None:
            existing_row.invite_status = TeamInviteStatus.ACCEPTED
            existing_row.invited_email = user.email.lower()
            db.add(existing_row)
        else:
            db.add(
                TeamMember(
                    team_id=team.id,
                    workspace_id=workspace.id,
                    user_id=user.id,
                    invited_email=user.email.lower(),
                    role_in_team=TeamMemberRole.MEMBER,
                    invite_status=TeamInviteStatus.ACCEPTED,
                )
            )

        db.flush()
        db.refresh(team)
        cls.recalculate_team_status(db, team, workspace)
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=user.id,
                action="team.joined_by_code",
                target_type="team",
                target_id=team.id,
                metadata_json={"team_name": team.team_name, "user_email": user.email},
            )
        )
        db.commit()
        db.refresh(team)
        return cls.serialize_team(db, team, workspace, current_user_id=user.id)

    @classmethod
    def rotate_join_code(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        actor_role: WorkspaceRole,
        team_id: str,
    ) -> TeamResponse:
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
            raise TeamError("Team not found.", status_code=404, code="TEAM_NOT_FOUND")
        if team.lead_user_id != actor.id and actor_role != WorkspaceRole.TENANT_ADMIN:
            raise TeamError(
                "Only the team lead or a Tenant Admin can rotate the team join code.",
                status_code=403,
                code="LEAD_OR_ADMIN_REQUIRED",
            )

        old_code = team.join_code
        new_code = cls.generate_unique_join_code(db, workspace.id)
        team.join_code = new_code
        team.join_code_rotated_at = _utcnow()
        db.add(team)
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="team.code_rotated",
                target_type="team",
                target_id=team.id,
                metadata_json={
                    "team_name": team.team_name,
                    "previous_code_suffix": old_code[-4:],
                    "new_code_suffix": new_code[-4:],
                },
            )
        )
        db.commit()
        db.refresh(team)
        return cls.serialize_team(db, team, workspace, current_user_id=actor.id)

    @classmethod
    def set_join_code_enabled(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        actor_role: WorkspaceRole,
        team_id: str,
        enabled: bool,
    ) -> TeamResponse:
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
            raise TeamError("Team not found.", status_code=404, code="TEAM_NOT_FOUND")
        if team.lead_user_id != actor.id and actor_role != WorkspaceRole.TENANT_ADMIN:
            raise TeamError(
                "Only the team lead or a Tenant Admin can toggle team joining.",
                status_code=403,
                code="LEAD_OR_ADMIN_REQUIRED",
            )

        team.join_code_enabled = enabled
        db.add(team)
        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="team.code_toggled",
                target_type="team",
                target_id=team.id,
                metadata_json={"enabled": enabled},
            )
        )
        db.commit()
        db.refresh(team)
        return cls.serialize_team(db, team, workspace, current_user_id=actor.id)

    @classmethod
    def get_supervisor_assigned_roster(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        supervisor_user: User,
    ) -> AssignedRosterResponse:
        teams = list(
            db.execute(
                select(Team)
                .options(joinedload(Team.members))
                .where(
                    Team.workspace_id == workspace.id,
                    Team.supervisor_user_id == supervisor_user.id,
                )
                .order_by(Team.created_at.desc())
            )
            .unique()
            .scalars()
            .all()
        )
        serialized_teams = [
            cls.serialize_team(db, t, workspace, current_user_id=supervisor_user.id)
            for t in teams
        ]

        students: list[AssignedStudentItem] = []
        for t_resp in serialized_teams:
            for m in t_resp.members:
                if not m.user_id:
                    continue
                students.append(
                    AssignedStudentItem(
                        user_id=m.user_id,
                        full_name=m.full_name or m.email,
                        email=m.email,
                        registration_id=m.registration_id,
                        team_id=t_resp.id,
                        team_name=t_resp.team_name,
                        team_group_number=t_resp.group_number,
                        team_group_label=t_resp.group_label,
                        team_status=t_resp.status,
                        role_in_team=m.role_in_team,
                    )
                )

        return AssignedRosterResponse(teams=serialized_teams, students=students)

    @classmethod
    def get_supervisor_assigned_team(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        supervisor_user: User,
        team_id: str,
    ) -> TeamResponse:
        team = (
            db.execute(
                select(Team)
                .options(joinedload(Team.members))
                .where(
                    Team.id == team_id,
                    Team.workspace_id == workspace.id,
                    Team.supervisor_user_id == supervisor_user.id,
                )
            )
            .unique()
            .scalar_one_or_none()
        )
        if team is None:
            raise TeamError(
                "Assigned team not found in active workspace.",
                status_code=404,
                code="TEAM_NOT_FOUND",
            )
        return cls.serialize_team(db, team, workspace, current_user_id=supervisor_user.id)
