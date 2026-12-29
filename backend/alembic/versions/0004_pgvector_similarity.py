"""Add pgvector extension, proposal_embeddings HNSW index, similarity runs/matches, and calibration.

Revision ID: 0004_pgvector_similarity
Revises: 0003_teams_convener_staff
Create Date: 2026-12-29 00:05:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

revision: str = "0004_pgvector_similarity"
down_revision: str | None = "0003_teams_convener_staff"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    json_type = postgresql.JSONB(astext_type=sa.Text()) if is_pg else sa.JSON()
    vec_type = Vector(384) if is_pg else sa.JSON()

    if is_pg:
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    # 1. proposal_embeddings
    op.create_table(
        "proposal_embeddings",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            sa.String(length=36),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "proposal_id",
            sa.String(length=36),
            sa.ForeignKey("proposals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("section_key", sa.String(length=32), nullable=False),
        sa.Column("embedding", vec_type, nullable=False),
        sa.Column("model_name", sa.String(length=128), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "proposal_id", "section_key", name="uq_proposal_embedding_section"
        ),
    )
    op.create_index(
        "ix_proposal_embeddings_workspace_id",
        "proposal_embeddings",
        ["workspace_id"],
    )
    op.create_index(
        "ix_proposal_embeddings_proposal_id",
        "proposal_embeddings",
        ["proposal_id"],
    )
    op.create_index(
        "ix_proposal_embeddings_ws_section",
        "proposal_embeddings",
        ["workspace_id", "section_key"],
    )
    if is_pg:
        op.execute(
            "CREATE INDEX ix_proposal_embeddings_hnsw "
            "ON proposal_embeddings USING hnsw (embedding vector_cosine_ops)"
        )

    # 2. calibration_configs
    op.create_table(
        "calibration_configs",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            sa.String(length=36),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "active_semantic_weight", sa.Float(), nullable=False, server_default="0.4"
        ),
        sa.Column(
            "active_problem_weight", sa.Float(), nullable=False, server_default="0.3"
        ),
        sa.Column(
            "active_architecture_weight", sa.Float(), nullable=False, server_default="0.3"
        ),
        sa.Column(
            "active_tech_stack_weight", sa.Float(), nullable=False, server_default="0.0"
        ),
        sa.Column(
            "active_graph_lineage_weight", sa.Float(), nullable=False, server_default="0.0"
        ),
        sa.Column(
            "draft_semantic_weight", sa.Float(), nullable=False, server_default="0.4"
        ),
        sa.Column(
            "draft_problem_weight", sa.Float(), nullable=False, server_default="0.3"
        ),
        sa.Column(
            "draft_architecture_weight", sa.Float(), nullable=False, server_default="0.3"
        ),
        sa.Column(
            "draft_tech_stack_weight", sa.Float(), nullable=False, server_default="0.0"
        ),
        sa.Column(
            "draft_graph_lineage_weight", sa.Float(), nullable=False, server_default="0.0"
        ),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "replay_pending", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column(
            "updated_by_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_calibration_configs_workspace_id",
        "calibration_configs",
        ["workspace_id"],
        unique=True,
    )

    # 3. similarity_runs
    op.create_table(
        "similarity_runs",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "workspace_id",
            sa.String(length=36),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_proposal_id",
            sa.String(length=36),
            sa.ForeignKey("proposals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "calibration_version", sa.Integer(), nullable=False, server_default="1"
        ),
        sa.Column(
            "overall_novelty_score", sa.Float(), nullable=False, server_default="100.0"
        ),
        sa.Column(
            "max_archive_overlap", sa.Float(), nullable=False, server_default="0.0"
        ),
        sa.Column(
            "max_semantic_score", sa.Float(), nullable=False, server_default="0.0"
        ),
        sa.Column(
            "max_arch_stack_overlap", sa.Float(), nullable=False, server_default="0.0"
        ),
        sa.Column("candidate_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_stale", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_similarity_runs_workspace_id", "similarity_runs", ["workspace_id"]
    )
    op.create_index(
        "ix_similarity_runs_source_proposal_id",
        "similarity_runs",
        ["source_proposal_id"],
    )
    op.create_index(
        "ix_similarity_runs_ws_proposal_created",
        "similarity_runs",
        ["workspace_id", "source_proposal_id", "created_at"],
    )

    # 4. similarity_matches
    op.create_table(
        "similarity_matches",
        sa.Column("id", sa.String(length=36), primary_key=True, nullable=False),
        sa.Column(
            "run_id",
            sa.String(length=36),
            sa.ForeignKey("similarity_runs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workspace_id",
            sa.String(length=36),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_proposal_id",
            sa.String(length=36),
            sa.ForeignKey("proposals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "target_proposal_id",
            sa.String(length=36),
            sa.ForeignKey("proposals.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("composite_score", sa.Float(), nullable=False),
        sa.Column("semantic_score", sa.Float(), nullable=False),
        sa.Column("problem_score", sa.Float(), nullable=False),
        sa.Column("architecture_score", sa.Float(), nullable=False),
        sa.Column("tech_stack_score", sa.Float(), nullable=False),
        sa.Column(
            "graph_lineage_score", sa.Float(), nullable=False, server_default="0.0"
        ),
        sa.Column("shared_phrases_json", json_type, nullable=False),
        sa.Column(
            "assessment", sa.String(length=32), nullable=False, server_default="distinct"
        ),
        sa.Column("verdict_note", sa.Text(), nullable=True),
        sa.Column(
            "decided_by_user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "calibration_version", sa.Integer(), nullable=False, server_default="1"
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index("ix_similarity_matches_run_id", "similarity_matches", ["run_id"])
    op.create_index(
        "ix_similarity_matches_workspace_id", "similarity_matches", ["workspace_id"]
    )
    op.create_index(
        "ix_similarity_matches_source_proposal_id",
        "similarity_matches",
        ["source_proposal_id"],
    )
    op.create_index(
        "ix_similarity_matches_target_proposal_id",
        "similarity_matches",
        ["target_proposal_id"],
    )
    op.create_index(
        "ix_similarity_matches_ws_source",
        "similarity_matches",
        ["workspace_id", "source_proposal_id"],
    )
    op.create_index(
        "ix_similarity_matches_source_target",
        "similarity_matches",
        ["source_proposal_id", "target_proposal_id"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    op.drop_index("ix_similarity_matches_source_target", table_name="similarity_matches")
    op.drop_index("ix_similarity_matches_ws_source", table_name="similarity_matches")
    op.drop_index("ix_similarity_matches_target_proposal_id", table_name="similarity_matches")
    op.drop_index("ix_similarity_matches_source_proposal_id", table_name="similarity_matches")
    op.drop_index("ix_similarity_matches_workspace_id", table_name="similarity_matches")
    op.drop_index("ix_similarity_matches_run_id", table_name="similarity_matches")
    op.drop_table("similarity_matches")

    op.drop_index("ix_similarity_runs_ws_proposal_created", table_name="similarity_runs")
    op.drop_index("ix_similarity_runs_source_proposal_id", table_name="similarity_runs")
    op.drop_index("ix_similarity_runs_workspace_id", table_name="similarity_runs")
    op.drop_table("similarity_runs")

    op.drop_index("ix_calibration_configs_workspace_id", table_name="calibration_configs")
    op.drop_table("calibration_configs")

    if is_pg:
        op.execute("DROP INDEX IF EXISTS ix_proposal_embeddings_hnsw")
    op.drop_index("ix_proposal_embeddings_ws_section", table_name="proposal_embeddings")
    op.drop_index("ix_proposal_embeddings_proposal_id", table_name="proposal_embeddings")
    op.drop_index("ix_proposal_embeddings_workspace_id", table_name="proposal_embeddings")
    op.drop_table("proposal_embeddings")
