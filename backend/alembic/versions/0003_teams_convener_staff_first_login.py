"""Add teams, team_members, audit_events, convener/staff flags, and must_change_password.

Revision ID: 0003_teams_convener_staff_first_login
Revises: 0002_auth_workspaces_rbac
Create Date: 2026-12-28
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_teams_convener_staff"
down_revision: str | None = "0002_auth_workspaces_rbac"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )

    op.add_column(
        "workspaces",
        sa.Column("min_team_size", sa.Integer(), nullable=False, server_default="2"),
    )
    op.add_column(
        "workspaces",
        sa.Column("max_team_size", sa.Integer(), nullable=False, server_default="4"),
    )

    op.add_column(
        "workspace_memberships",
        sa.Column(
            "is_convener",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.add_column(
        "workspace_memberships",
        sa.Column("registration_id", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "workspace_memberships",
        sa.Column(
            "invite_status",
            sa.String(length=32),
            nullable=False,
            server_default="accepted",
        ),
    )
    op.add_column(
        "workspace_memberships",
        sa.Column(
            "credentials_status",
            sa.String(length=32),
            nullable=False,
            server_default="active",
        ),
    )
    op.create_unique_constraint(
        "uq_membership_workspace_registration_id",
        "workspace_memberships",
        ["workspace_id", "registration_id"],
    )

    op.create_table(
        "teams",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.String(length=36),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("team_name", sa.String(length=160), nullable=False),
        sa.Column("cohort", sa.String(length=64), nullable=False, server_default="Fall 2026"),
        sa.Column(
            "lead_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "supervisor_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="forming"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_teams_workspace_id", "teams", ["workspace_id"])
    op.create_index("ix_teams_lead_user_id", "teams", ["lead_user_id"])
    op.create_index("ix_teams_supervisor_user_id", "teams", ["supervisor_user_id"])
    op.create_index("ix_teams_workspace_status", "teams", ["workspace_id", "status"])
    op.create_index(
        "ix_teams_workspace_supervisor",
        "teams",
        ["workspace_id", "supervisor_user_id"],
    )

    op.create_table(
        "team_members",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "team_id",
            sa.String(length=36),
            sa.ForeignKey("teams.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workspace_id",
            sa.String(length=36),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=True,
        ),
        sa.Column("invited_email", sa.String(length=255), nullable=False),
        sa.Column("role_in_team", sa.String(length=16), nullable=False, server_default="member"),
        sa.Column("invite_status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_team_members_team_id", "team_members", ["team_id"])
    op.create_index("ix_team_members_workspace_id", "team_members", ["workspace_id"])
    op.create_index("ix_team_members_user_id", "team_members", ["user_id"])
    op.create_index(
        "ix_team_members_workspace_user", "team_members", ["workspace_id", "user_id"]
    )
    op.create_index(
        "ix_team_members_workspace_email",
        "team_members",
        ["workspace_id", "invited_email"],
    )

    op.add_column(
        "proposals",
        sa.Column(
            "team_id",
            sa.String(length=36),
            sa.ForeignKey("teams.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index("ix_proposals_team_id", "proposals", ["team_id"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.String(length=36),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "actor_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column("target_id", sa.String(length=64), nullable=False),
        sa.Column(
            "metadata_json",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_workspace_id", "audit_events", ["workspace_id"])
    op.create_index("ix_audit_events_actor_user_id", "audit_events", ["actor_user_id"])
    op.create_index("ix_audit_events_action", "audit_events", ["action"])
    op.create_index(
        "ix_audit_events_workspace_created",
        "audit_events",
        ["workspace_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_audit_events_workspace_created", table_name="audit_events")
    op.drop_index("ix_audit_events_action", table_name="audit_events")
    op.drop_index("ix_audit_events_actor_user_id", table_name="audit_events")
    op.drop_index("ix_audit_events_workspace_id", table_name="audit_events")
    op.drop_table("audit_events")

    op.drop_index("ix_proposals_team_id", table_name="proposals")
    op.drop_column("proposals", "team_id")

    op.drop_index("ix_team_members_workspace_email", table_name="team_members")
    op.drop_index("ix_team_members_workspace_user", table_name="team_members")
    op.drop_index("ix_team_members_user_id", table_name="team_members")
    op.drop_index("ix_team_members_workspace_id", table_name="team_members")
    op.drop_index("ix_team_members_team_id", table_name="team_members")
    op.drop_table("team_members")

    op.drop_index("ix_teams_workspace_supervisor", table_name="teams")
    op.drop_index("ix_teams_workspace_status", table_name="teams")
    op.drop_index("ix_teams_supervisor_user_id", table_name="teams")
    op.drop_index("ix_teams_lead_user_id", table_name="teams")
    op.drop_index("ix_teams_workspace_id", table_name="teams")
    op.drop_table("teams")

    op.drop_constraint(
        "uq_membership_workspace_registration_id",
        "workspace_memberships",
        type_="unique",
    )
    op.drop_column("workspace_memberships", "credentials_status")
    op.drop_column("workspace_memberships", "invite_status")
    op.drop_column("workspace_memberships", "registration_id")
    op.drop_column("workspace_memberships", "is_convener")

    op.drop_column("workspaces", "max_team_size")
    op.drop_column("workspaces", "min_team_size")
    op.drop_column("users", "must_change_password")
