"""Add workspace-scoped team join_code, join_code_enabled, and join_code_rotated_at columns.

Revision ID: 0005_team_join_codes
Revises: 0004_pgvector_similarity
Create Date: 2026-12-29 18:55:00.000000
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_team_join_codes"
down_revision: str | None = "0004_pgvector_similarity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _deterministic_code(team_id: str, salt: int = 0) -> str:
    digest = hashlib.sha256(f"{team_id}:{salt}".encode()).digest()
    chars = [_ALPHABET[b % len(_ALPHABET)] for b in digest[:8]]
    return f"{''.join(chars[:4])}-{''.join(chars[4:8])}"


def upgrade() -> None:
    op.add_column("teams", sa.Column("join_code", sa.String(length=16), nullable=True))
    op.add_column(
        "teams",
        sa.Column(
            "join_code_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )
    op.add_column(
        "teams",
        sa.Column("join_code_rotated_at", sa.DateTime(timezone=True), nullable=True),
    )

    # Backfill deterministic, workspace-unique join codes for any existing teams
    bind = op.get_bind()
    rows = bind.execute(sa.text("SELECT id, workspace_id FROM teams")).fetchall()
    used_by_ws: dict[str, set[str]] = {}
    for team_id, workspace_id in rows:
        ws_used = used_by_ws.setdefault(str(workspace_id), set())
        salt = 0
        code = _deterministic_code(str(team_id), salt)
        while code in ws_used:
            salt += 1
            code = _deterministic_code(str(team_id), salt)
        ws_used.add(code)
        bind.execute(
            sa.text(
                "UPDATE teams SET join_code = :code, join_code_rotated_at = CURRENT_TIMESTAMP "
                "WHERE id = :tid"
            ),
            {"code": code, "tid": team_id},
        )

    op.alter_column("teams", "join_code", existing_type=sa.String(length=16), nullable=False)
    op.create_unique_constraint(
        "uq_teams_workspace_join_code", "teams", ["workspace_id", "join_code"]
    )
    op.create_index(
        "ix_teams_workspace_join_code", "teams", ["workspace_id", "join_code"]
    )


def downgrade() -> None:
    op.drop_index("ix_teams_workspace_join_code", table_name="teams")
    op.drop_constraint("uq_teams_workspace_join_code", "teams", type_="unique")
    op.drop_column("teams", "join_code_rotated_at")
    op.drop_column("teams", "join_code_enabled")
    op.drop_column("teams", "join_code")
