"""Upgrade similarity calibration and match persistence from 5 factors to 10 factors.

Revision ID: 0006_ten_factor_similarity
Revises: 0005_team_join_codes
Create Date: 2026-12-30 21:16:00.000000
"""

from __future__ import annotations

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0006_ten_factor_similarity"
down_revision: str | None = "0005_team_join_codes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_JSON_TYPE = sa.JSON().with_variant(JSONB, "postgresql")


def _legacy_weights_to_ten(
    semantic: float,
    problem: float,
    architecture: float,
    tech_stack: float,
    graph_lineage: float,
) -> dict[str, float]:
    half_prob = round(float(problem) / 2.0, 4)
    other_prob = round(float(problem) - half_prob, 4)
    return {
        "semantic": round(float(semantic), 4),
        "problem_statement": half_prob,
        "proposed_solution": other_prob,
        "objectives": 0.0,
        "research_questions": 0.0,
        "key_features": 0.0,
        "architecture": round(float(architecture), 4),
        "tech_stack": round(float(tech_stack), 4),
        "datasets_inputs": 0.0,
        "graph_lineage": round(float(graph_lineage), 4),
    }


def upgrade() -> None:
    op.add_column(
        "calibration_configs",
        sa.Column("active_weights_json", _JSON_TYPE, nullable=True),
    )
    op.add_column(
        "calibration_configs",
        sa.Column("draft_weights_json", _JSON_TYPE, nullable=True),
    )
    op.add_column(
        "similarity_matches",
        sa.Column("factor_scores_json", _JSON_TYPE, nullable=True),
    )

    conn = op.get_bind()

    # Backfill existing calibration_configs from legacy 5-factor float columns
    cfg_rows = conn.execute(
        sa.text(
            "SELECT id, active_semantic_weight, active_problem_weight, "
            "active_architecture_weight, active_tech_stack_weight, active_graph_lineage_weight, "
            "draft_semantic_weight, draft_problem_weight, draft_architecture_weight, "
            "draft_tech_stack_weight, draft_graph_lineage_weight "
            "FROM calibration_configs"
        )
    ).fetchall()
    for row in cfg_rows:
        active_map = _legacy_weights_to_ten(row[1], row[2], row[3], row[4], row[5])
        draft_map = _legacy_weights_to_ten(row[6], row[7], row[8], row[9], row[10])
        conn.execute(
            sa.text(
                "UPDATE calibration_configs "
                "SET active_weights_json = :active_w, draft_weights_json = :draft_w "
                "WHERE id = :id"
            ),
            {
                "id": row[0],
                "active_w": json.dumps(active_map),
                "draft_w": json.dumps(draft_map),
            },
        )

    # Backfill existing similarity_matches with legacy scores + null for newly unbundled factors
    match_rows = conn.execute(
        sa.text(
            "SELECT id, semantic_score, problem_score, architecture_score, "
            "tech_stack_score, graph_lineage_score "
            "FROM similarity_matches"
        )
    ).fetchall()
    for row in match_rows:
        scores_map = {
            "semantic": round(float(row[1]), 4),
            "problem_statement": round(float(row[2]), 4),
            "proposed_solution": round(float(row[2]), 4),
            "objectives": None,
            "research_questions": None,
            "key_features": None,
            "architecture": round(float(row[3]), 4),
            "tech_stack": round(float(row[4]), 4),
            "datasets_inputs": None,
            "graph_lineage": round(float(row[5]), 4) if float(row[5]) > 0.0 else None,
        }
        conn.execute(
            sa.text(
                "UPDATE similarity_matches SET factor_scores_json = :scores WHERE id = :id"
            ),
            {"id": row[0], "scores": json.dumps(scores_map)},
        )

    # Enforce NOT NULL after backfill
    with op.batch_alter_table("calibration_configs") as batch_op:
        batch_op.alter_column(
            "active_weights_json", existing_type=_JSON_TYPE, nullable=False
        )
        batch_op.alter_column(
            "draft_weights_json", existing_type=_JSON_TYPE, nullable=False
        )
    with op.batch_alter_table("similarity_matches") as batch_op:
        batch_op.alter_column(
            "factor_scores_json", existing_type=_JSON_TYPE, nullable=False
        )


def downgrade() -> None:
    op.drop_column("similarity_matches", "factor_scores_json")
    op.drop_column("calibration_configs", "draft_weights_json")
    op.drop_column("calibration_configs", "active_weights_json")
