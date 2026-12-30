from __future__ import annotations

import uuid
from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy import Enum as SqlEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_uuid() -> str:
    return str(uuid.uuid4())


class TeamStatus(str, Enum):
    """Lifecycle states for a student-owned FYP team."""

    FORMING = "forming"
    AWAITING_SUPERVISOR = "awaiting_supervisor"
    ACTIVE = "active"
    ARCHIVED = "archived"


class TeamMemberRole(str, Enum):
    """Role within a student team."""

    LEAD = "lead"
    MEMBER = "member"


class TeamInviteStatus(str, Enum):
    """Invitation state for a team membership record."""

    ACCEPTED = "accepted"
    PENDING = "pending"
    DECLINED = "declined"
    REVOKED = "revoked"


class Team(Base):
    """Student-owned project team scoped to a single workspace."""

    __tablename__ = "teams"
    __table_args__ = (
        UniqueConstraint("workspace_id", "join_code", name="uq_teams_workspace_join_code"),
        UniqueConstraint(
            "workspace_id",
            "cohort",
            "group_number",
            name="uq_teams_workspace_cohort_group_number",
        ),
        Index("ix_teams_workspace_status", "workspace_id", "status"),
        Index("ix_teams_workspace_supervisor", "workspace_id", "supervisor_user_id"),
        Index("ix_teams_workspace_join_code", "workspace_id", "join_code"),
        Index("ix_teams_workspace_cohort_group", "workspace_id", "cohort", "group_number"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    team_name: Mapped[str] = mapped_column(String(160), nullable=False)
    cohort: Mapped[str] = mapped_column(String(64), nullable=False, default="Fall 2026")
    group_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    lead_user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supervisor_user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    join_code: Mapped[str] = mapped_column(String(16), nullable=False)
    join_code_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    join_code_rotated_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, default=_utcnow
    )
    status: Mapped[TeamStatus] = mapped_column(
        SqlEnum(TeamStatus, name="team_status", native_enum=False),
        nullable=False,
        default=TeamStatus.FORMING,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    members: Mapped[list[TeamMember]] = relationship(
        "TeamMember",
        back_populates="team",
        cascade="all, delete-orphan",
    )


class TeamMember(Base):
    """Accepted or invited member of a student team."""

    __tablename__ = "team_members"
    __table_args__ = (
        Index("ix_team_members_workspace_user", "workspace_id", "user_id"),
        Index("ix_team_members_workspace_email", "workspace_id", "invited_email"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    team_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("teams.id", ondelete="CASCADE"), nullable=False, index=True
    )
    workspace_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True
    )
    invited_email: Mapped[str] = mapped_column(String(255), nullable=False)
    role_in_team: Mapped[TeamMemberRole] = mapped_column(
        SqlEnum(TeamMemberRole, name="team_member_role", native_enum=False),
        nullable=False,
        default=TeamMemberRole.MEMBER,
    )
    invite_status: Mapped[TeamInviteStatus] = mapped_column(
        SqlEnum(TeamInviteStatus, name="team_invite_status", native_enum=False),
        nullable=False,
        default=TeamInviteStatus.PENDING,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    team: Mapped[Team] = relationship("Team", back_populates="members")
