from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

DEFAULT_EMBEDDING_DIM = 384

EMBEDDING_SECTIONS: tuple[str, ...] = (
    "full",
    "problem_statement",
    "proposed_solution",
    "objectives",
    "research_questions",
    "key_features",
    "architecture_summary",
    "datasets_or_inputs",
)

TEN_FACTOR_KEYS: tuple[str, ...] = (
    "semantic",
    "problem_statement",
    "proposed_solution",
    "objectives",
    "research_questions",
    "key_features",
    "architecture",
    "tech_stack",
    "datasets_inputs",
    "graph_lineage",
)

DEFAULT_TEN_FACTOR_WEIGHTS: dict[str, float] = {
    "semantic": 0.20,
    "problem_statement": 0.15,
    "proposed_solution": 0.15,
    "objectives": 0.10,
    "research_questions": 0.05,
    "key_features": 0.10,
    "architecture": 0.10,
    "tech_stack": 0.10,
    "datasets_inputs": 0.05,
    "graph_lineage": 0.00,
}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _new_uuid() -> str:
    return str(uuid.uuid4())


class ProposalEmbedding(Base):
    """Section-level pgvector embeddings for a DNA_EXTRACTED proposal."""

    __tablename__ = "proposal_embeddings"
    __table_args__ = (
        UniqueConstraint(
            "proposal_id", "section_key", name="uq_proposal_embedding_section"
        ),
        Index("ix_proposal_embeddings_ws_section", "workspace_id", "section_key"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    workspace_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    proposal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("proposals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    section_key: Mapped[str] = mapped_column(String(32), nullable=False)
    embedding: Mapped[list[float]] = mapped_column(
        Vector(DEFAULT_EMBEDDING_DIM).with_variant(JSON, "sqlite"),
        nullable=False,
    )
    model_name: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class CalibrationConfig(Base):
    """Per-workspace 5-factor similarity calibration weights and replay state."""

    __tablename__ = "calibration_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    workspace_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )

    # Active applied weights (default pre-Neo4j: 40% semantic, 30% problem, 30% arch)
    active_semantic_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.40
    )
    active_problem_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.30
    )
    active_architecture_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.30
    )
    active_tech_stack_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    active_graph_lineage_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )

    # Draft weights pending replay
    draft_semantic_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.40
    )
    draft_problem_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.30
    )
    draft_architecture_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.30
    )
    draft_tech_stack_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )
    draft_graph_lineage_weight: Mapped[float] = mapped_column(
        Float, nullable=False, default=0.0
    )

    # 10-factor JSONB/JSON active & draft weights (authoritative; synced with legacy columns)
    active_weights_json: Mapped[dict[str, float]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=lambda: dict(DEFAULT_TEN_FACTOR_WEIGHTS),
    )
    draft_weights_json: Mapped[dict[str, float]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=lambda: dict(DEFAULT_TEN_FACTOR_WEIGHTS),
    )

    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    replay_pending: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    updated_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class SimilarityRun(Base):
    """Snapshot of a multi-factor similarity computation for one source proposal."""

    __tablename__ = "similarity_runs"
    __table_args__ = (
        Index(
            "ix_similarity_runs_ws_proposal_created",
            "workspace_id",
            "source_proposal_id",
            "created_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    workspace_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_proposal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("proposals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    calibration_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    overall_novelty_score: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    max_archive_overlap: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    max_semantic_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    max_arch_stack_overlap: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    candidate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    matches: Mapped[list[SimilarityMatch]] = relationship(
        "SimilarityMatch",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="SimilarityMatch.composite_score.desc()",
    )


class SimilarityMatch(Base):
    """Persisted pairwise similarity breakdown and optional faculty/admin verdict."""

    __tablename__ = "similarity_matches"
    __table_args__ = (
        Index("ix_similarity_matches_ws_source", "workspace_id", "source_proposal_id"),
        Index(
            "ix_similarity_matches_source_target",
            "source_proposal_id",
            "target_proposal_id",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_uuid)
    run_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("similarity_runs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    workspace_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source_proposal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("proposals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    target_proposal_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("proposals.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    composite_score: Mapped[float] = mapped_column(Float, nullable=False)
    semantic_score: Mapped[float] = mapped_column(Float, nullable=False)
    problem_score: Mapped[float] = mapped_column(Float, nullable=False)
    architecture_score: Mapped[float] = mapped_column(Float, nullable=False)
    tech_stack_score: Mapped[float] = mapped_column(Float, nullable=False)
    graph_lineage_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)

    shared_phrases_json: Mapped[dict[str, Any]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=dict,
    )
    factor_scores_json: Mapped[dict[str, float | None]] = mapped_column(
        JSON().with_variant(JSONB, "postgresql"),
        nullable=False,
        default=dict,
    )
    assessment: Mapped[str] = mapped_column(String(32), nullable=False, default="distinct")
    verdict_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    decided_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    calibration_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )

    run: Mapped[SimilarityRun] = relationship("SimilarityRun", back_populates="matches")
