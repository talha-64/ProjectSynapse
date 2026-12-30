from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, get_settings
from app.core.security import (
    RBAC_MATRIX_SPEC,
    RBAC_SCOPE_RULES,
    create_access_token,
    has_permission,
)
from app.models.audit import AuditEvent
from app.models.auth import User, Workspace, WorkspaceMembership, WorkspaceRole
from app.models.proposal import Proposal
from app.schemas.auth import WorkspaceSummaryLite
from app.schemas.workspace import (
    RolePermissionRow,
    TenantSettingsResponse,
    TenantSettingsUpdateRequest,
    WorkspaceRBACResponse,
    WorkspaceSwitchResponse,
)


class WorkspaceAccessError(PermissionError):
    """Raised when a user lacks membership or required role in a workspace."""


class WorkspaceNotFoundError(LookupError):
    """Raised when a requested workspace does not exist."""


class WorkspaceService:
    """Manages multi-tenant workspaces, memberships, switching, and tenant config."""

    @staticmethod
    def ensure_default_workspace(db: Session, settings: Settings) -> Workspace:
        stmt = select(Workspace).where(Workspace.slug == settings.DEFAULT_WORKSPACE_SLUG)
        workspace = db.execute(stmt).scalar_one_or_none()
        if workspace is not None:
            return workspace

        workspace = Workspace(
            slug=settings.DEFAULT_WORKSPACE_SLUG,
            name=settings.DEFAULT_WORKSPACE_NAME,
            description=settings.DEFAULT_WORKSPACE_DESCRIPTION,
            isolation_enforced=True,
            max_upload_size_mb=settings.MAX_UPLOAD_SIZE_MB,
            min_similarity_score_pct=settings.DEFAULT_MIN_SIMILARITY_SCORE_PCT,
            min_team_size=2,
            max_team_size=4,
        )
        db.add(workspace)
        db.commit()
        db.refresh(workspace)
        return workspace

    @staticmethod
    def _count_proposals_by_slug(db: Session, slugs: list[str]) -> dict[str, int]:
        if not slugs:
            return {}
        stmt = (
            select(Proposal.tenant_id, func.count(Proposal.id))
            .where(Proposal.tenant_id.in_(slugs))
            .group_by(Proposal.tenant_id)
        )
        return {row[0]: int(row[1]) for row in db.execute(stmt).all()}

    @classmethod
    def to_summary(
        cls,
        workspace: Workspace,
        role: WorkspaceRole,
        proposal_count: int,
        *,
        is_convener: bool = False,
        registration_id: str | None = None,
        allow_upload_without_supervisor: bool | None = None,
    ) -> WorkspaceSummaryLite:
        effective_convener = bool(role == WorkspaceRole.FACULTY_EVALUATOR and is_convener)
        bypass_flag = (
            allow_upload_without_supervisor
            if allow_upload_without_supervisor is not None
            else get_settings().is_supervisor_upload_gate_bypassed
        )
        return WorkspaceSummaryLite(
            id=workspace.id,
            slug=workspace.slug,
            name=workspace.name,
            description=workspace.description,
            role=role,
            is_convener=effective_convener,
            registration_id=registration_id,
            proposal_count=proposal_count,
            isolation_enforced=workspace.isolation_enforced,
            max_upload_size_mb=workspace.max_upload_size_mb,
            min_similarity_score_pct=workspace.min_similarity_score_pct,
            min_team_size=workspace.min_team_size,
            max_team_size=workspace.max_team_size,
            active_fyp_tenure=workspace.active_fyp_tenure,
            allow_upload_without_supervisor=bypass_flag,
        )

    @classmethod
    def list_user_workspaces(
        cls, db: Session, user_id: str
    ) -> list[WorkspaceSummaryLite]:
        stmt = (
            select(WorkspaceMembership)
            .options(joinedload(WorkspaceMembership.workspace))
            .where(WorkspaceMembership.user_id == user_id)
            .order_by(WorkspaceMembership.created_at.asc())
        )
        memberships = list(db.execute(stmt).scalars().all())
        slugs = [m.workspace.slug for m in memberships if m.workspace is not None]
        counts = cls._count_proposals_by_slug(db, slugs)
        return [
            cls.to_summary(
                m.workspace,
                m.role,
                counts.get(m.workspace.slug, 0),
                is_convener=m.is_convener,
                registration_id=m.registration_id,
            )
            for m in memberships
            if m.workspace is not None
        ]

    @classmethod
    def get_membership(
        cls, db: Session, user_id: str, workspace_id: str
    ) -> WorkspaceMembership | None:
        stmt = (
            select(WorkspaceMembership)
            .options(joinedload(WorkspaceMembership.workspace))
            .where(
                WorkspaceMembership.user_id == user_id,
                WorkspaceMembership.workspace_id == workspace_id,
            )
        )
        return db.execute(stmt).scalar_one_or_none()

    @classmethod
    def switch_workspace(
        cls,
        db: Session,
        *,
        user: User,
        workspace_id: str,
        settings: Settings,
    ) -> WorkspaceSwitchResponse:
        if user.must_change_password:
            raise WorkspaceAccessError(
                "You must change your temporary password before entering a workspace."
            )
        membership = cls.get_membership(db, user.id, workspace_id)
        if membership is None or membership.workspace is None:
            raise WorkspaceAccessError(
                "You do not have access to the requested workspace."
            )

        workspace = membership.workspace
        counts = cls._count_proposals_by_slug(db, [workspace.slug])
        is_convener = bool(
            membership.role == WorkspaceRole.FACULTY_EVALUATOR and membership.is_convener
        )
        summary = cls.to_summary(
            workspace,
            membership.role,
            counts.get(workspace.slug, 0),
            is_convener=is_convener,
            registration_id=membership.registration_id,
        )
        access_token = create_access_token(
            user_id=user.id,
            email=user.email,
            workspace_id=workspace.id,
            workspace_slug=workspace.slug,
            role=membership.role,
            is_convener=is_convener,
            settings=settings,
        )
        return WorkspaceSwitchResponse(
            access_token=access_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            active_workspace=summary,
            active_role=membership.role,
            is_convener=is_convener,
        )

    @classmethod
    def build_rbac_response(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        role: WorkspaceRole,
        is_convener: bool = False,
        registration_id: str | None = None,
        allow_upload_without_supervisor: bool | None = None,
    ) -> WorkspaceRBACResponse:
        counts = cls._count_proposals_by_slug(db, [workspace.slug])
        summary = cls.to_summary(
            workspace,
            role,
            counts.get(workspace.slug, 0),
            is_convener=is_convener,
            registration_id=registration_id,
            allow_upload_without_supervisor=allow_upload_without_supervisor,
        )
        permissions = [
            RolePermissionRow(
                key=row["key"],
                label=row["label"],
                student_submitter=row["roles"][WorkspaceRole.STUDENT_SUBMITTER],
                supervisor=row["roles"][WorkspaceRole.SUPERVISOR],
                faculty_evaluator=row["roles"][WorkspaceRole.FACULTY_EVALUATOR],
                tenant_admin=row["roles"][WorkspaceRole.TENANT_ADMIN],
            )
            for row in RBAC_MATRIX_SPEC
        ]
        return WorkspaceRBACResponse(
            workspace=summary,
            active_role=role,
            is_convener=bool(role == WorkspaceRole.FACULTY_EVALUATOR and is_convener),
            can_manage_settings=has_permission(
                role, "manage_roles_and_settings", is_convener=is_convener
            ),
            permissions=permissions,
            scope_rules=list(RBAC_SCOPE_RULES),
            settings=TenantSettingsResponse(
                isolation_enforced=workspace.isolation_enforced,
                max_upload_size_mb=workspace.max_upload_size_mb,
                min_similarity_score_pct=workspace.min_similarity_score_pct,
                min_team_size=workspace.min_team_size,
                max_team_size=workspace.max_team_size,
                active_fyp_tenure=workspace.active_fyp_tenure,
            ),
        )

    @classmethod
    def update_tenant_settings(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        role: WorkspaceRole,
        payload: TenantSettingsUpdateRequest,
        actor: User | None = None,
    ) -> WorkspaceRBACResponse:
        if not has_permission(role, "manage_roles_and_settings"):
            raise WorkspaceAccessError(
                "Only Tenant Admin users may modify workspace configuration."
            )
        previous_tenure = workspace.active_fyp_tenure
        workspace.max_upload_size_mb = payload.max_upload_size_mb
        workspace.min_similarity_score_pct = payload.min_similarity_score_pct
        if payload.active_fyp_tenure is not None:
            cleaned_tenure = payload.active_fyp_tenure.strip()
            if len(cleaned_tenure) < 4:
                raise WorkspaceAccessError(
                    "Active FYP tenure must be at least 4 characters "
                    "(e.g., '2026' or '2026–2027')."
                )
            workspace.active_fyp_tenure = cleaned_tenure
        db.add(workspace)
        if actor is not None and workspace.active_fyp_tenure != previous_tenure:
            db.add(
                AuditEvent(
                    workspace_id=workspace.id,
                    actor_user_id=actor.id,
                    action="fyp_tenure_updated",
                    target_type="workspace",
                    target_id=workspace.id,
                    metadata_json={
                        "previous_tenure": previous_tenure,
                        "active_fyp_tenure": workspace.active_fyp_tenure,
                    },
                )
            )
        db.commit()
        db.refresh(workspace)
        return cls.build_rbac_response(db, workspace=workspace, role=role)
