"""Add workspace active_fyp_tenure, team group_number, and cohort_id_series table.

Revision ID: 0007_governance_ids_tenure
Revises: 0006_ten_factor_similarity
Create Date: 2026-12-30 22:42:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_governance_ids_tenure"
down_revision: str | None = "0006_ten_factor_similarity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Workspace active FYP tenure (admin-managed, stamped on new teams)
    op.add_column(
        "workspaces",
        sa.Column(
            "active_fyp_tenure",
            sa.String(length=32),
            nullable=False,
            server_default="Fall 2026",
        ),
    )

    # 2. Team sequential group_number per (workspace_id, cohort)
    op.add_column(
        "teams",
        sa.Column("group_number", sa.Integer(), nullable=True),
    )

    # Deterministically backfill existing teams ordered by (created_at ASC, id ASC)
    conn = op.get_bind()
    rows = conn.execute(
        sa.text(
            "SELECT id, workspace_id, cohort FROM teams "
            "ORDER BY workspace_id ASC, cohort ASC, created_at ASC, id ASC"
        )
    ).fetchall()
    counters: dict[tuple[str, str], int] = {}
    for team_id, ws_id, cohort in rows:
        key = (str(ws_id), str(cohort))
        next_num = counters.get(key, 0) + 1
        counters[key] = next_num
        conn.execute(
            sa.text("UPDATE teams SET group_number = :num WHERE id = :tid"),
            {"num": next_num, "tid": team_id},
        )

    op.alter_column("teams", "group_number", existing_type=sa.Integer(), nullable=False)
    op.create_unique_constraint(
        "uq_teams_workspace_cohort_group_number",
        "teams",
        ["workspace_id", "cohort", "group_number"],
    )
    op.create_index(
        "ix_teams_workspace_cohort_group",
        "teams",
        ["workspace_id", "cohort", "group_number"],
    )

    # 3. Cohort ID Series table (faculty_evaluator-managed prefix + sequence generator)
    op.create_table(
        "cohort_id_series",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "workspace_id",
            sa.String(length=36),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("cohort", sa.String(length=64), nullable=False),
        sa.Column("prefix", sa.String(length=32), nullable=False),
        sa.Column(
            "next_sequence", sa.Integer(), nullable=False, server_default=sa.text("1")
        ),
        sa.Column(
            "zero_pad_width", sa.Integer(), nullable=False, server_default=sa.text("3")
        ),
        sa.Column(
            "auto_assign_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "updated_by_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "workspace_id",
            "cohort",
            name="uq_cohort_id_series_workspace_cohort",
        ),
    )
    op.create_index(
        "ix_cohort_id_series_workspace_id",
        "cohort_id_series",
        ["workspace_id"],
    )
    op.create_index(
        "ix_cohort_id_series_workspace_cohort",
        "cohort_id_series",
        ["workspace_id", "cohort"],
    )


def downgrade() -> None:
    op.drop_index("ix_cohort_id_series_workspace_cohort", table_name="cohort_id_series")
    op.drop_index("ix_cohort_id_series_workspace_id", table_name="cohort_id_series")
    op.drop_table("cohort_id_series")

    op.drop_index("ix_teams_workspace_cohort_group", table_name="teams")
    op.drop_constraint("uq_teams_workspace_cohort_group_number", "teams", type_="unique")
    op.drop_column("teams", "group_number")

    op.drop_column("workspaces", "active_fyp_tenure")
