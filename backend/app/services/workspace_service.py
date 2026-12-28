from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.core.security import RBAC_MATRIX_SPEC, create_access_token, has_permission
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
    ) -> WorkspaceSummaryLite:
        return WorkspaceSummaryLite(
            id=workspace.id,
            slug=workspace.slug,
            name=workspace.name,
            description=workspace.description,
            role=role,
            proposal_count=proposal_count,
            isolation_enforced=workspace.isolation_enforced,
            max_upload_size_mb=workspace.max_upload_size_mb,
            min_similarity_score_pct=workspace.min_similarity_score_pct,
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
            cls.to_summary(m.workspace, m.role, counts.get(m.workspace.slug, 0))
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
        membership = cls.get_membership(db, user.id, workspace_id)
        if membership is None or membership.workspace is None:
            raise WorkspaceAccessError(
                "You do not have access to the requested workspace."
            )

        workspace = membership.workspace
        counts = cls._count_proposals_by_slug(db, [workspace.slug])
        summary = cls.to_summary(workspace, membership.role, counts.get(workspace.slug, 0))
        access_token = create_access_token(
            user_id=user.id,
            email=user.email,
            workspace_id=workspace.id,
            workspace_slug=workspace.slug,
            role=membership.role,
            settings=settings,
        )
        return WorkspaceSwitchResponse(
            access_token=access_token,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            active_workspace=summary,
            active_role=membership.role,
        )

    @classmethod
    def build_rbac_response(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        role: WorkspaceRole,
    ) -> WorkspaceRBACResponse:
        counts = cls._count_proposals_by_slug(db, [workspace.slug])
        summary = cls.to_summary(workspace, role, counts.get(workspace.slug, 0))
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
            can_manage_settings=has_permission(role, "manage_roles_and_settings"),
            permissions=permissions,
            settings=TenantSettingsResponse(
                isolation_enforced=workspace.isolation_enforced,
                max_upload_size_mb=workspace.max_upload_size_mb,
                min_similarity_score_pct=workspace.min_similarity_score_pct,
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
    ) -> WorkspaceRBACResponse:
        if not has_permission(role, "manage_roles_and_settings"):
            raise WorkspaceAccessError(
                "Only Tenant Admin users may modify workspace configuration."
            )
        workspace.max_upload_size_mb = payload.max_upload_size_mb
        workspace.min_similarity_score_pct = payload.min_similarity_score_pct
        db.add(workspace)
        db.commit()
        db.refresh(workspace)
        return cls.build_rbac_response(db, workspace=workspace, role=role)
