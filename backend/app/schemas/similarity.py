from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class SimilarityAssessment(str, Enum):
    DISTINCT = "distinct"
    EVOLVED_LINEAGE = "evolved_lineage"
    DUPLICATE_OVERLAP = "duplicate_overlap"
    OVERLAP_FLAG = "overlap_flag"


class SnippetComparison(BaseModel):
    source_problem_excerpt: str = ""
    target_problem_excerpt: str = ""
    source_solution_excerpt: str = ""
    target_solution_excerpt: str = ""
    shared_phrases: list[str] = Field(default_factory=list)
    shared_concepts: list[str] = Field(default_factory=list)
    shared_tools: list[str] = Field(default_factory=list)
    shared_datasets: list[str] = Field(default_factory=list)


class FactorScores(BaseModel):
    """Per-factor similarity scores in [0.0, 1.0]; None when a section/source is missing."""

    semantic: float | None = Field(default=None, ge=0.0, le=1.0)
    problem_statement: float | None = Field(default=None, ge=0.0, le=1.0)
    proposed_solution: float | None = Field(default=None, ge=0.0, le=1.0)
    objectives: float | None = Field(default=None, ge=0.0, le=1.0)
    research_questions: float | None = Field(default=None, ge=0.0, le=1.0)
    key_features: float | None = Field(default=None, ge=0.0, le=1.0)
    architecture: float | None = Field(default=None, ge=0.0, le=1.0)
    tech_stack: float | None = Field(default=None, ge=0.0, le=1.0)
    datasets_inputs: float | None = Field(default=None, ge=0.0, le=1.0)
    graph_lineage: float | None = Field(default=None, ge=0.0, le=1.0)


class SimilarityMatchResponse(BaseModel):
    id: str
    run_id: str
    source_proposal_id: str
    target_proposal_id: str
    target_title: str
    target_domain: str
    target_cohort: str
    target_code: str
    composite_score: float = Field(ge=0.0, le=1.0)
    # Legacy 5 scalar fields preserved in sync for backward compatibility
    semantic_score: float = Field(ge=0.0, le=1.0)
    problem_score: float = Field(ge=0.0, le=1.0)
    architecture_score: float = Field(ge=0.0, le=1.0)
    tech_stack_score: float = Field(ge=0.0, le=1.0)
    graph_lineage_score: float = Field(default=0.0, ge=0.0, le=1.0)
    # Full 10-factor nullable breakdown
    factor_scores: FactorScores = Field(default_factory=FactorScores)
    assessment: SimilarityAssessment
    verdict_note: str | None = None
    decided_by_user_id: str | None = None
    decided_by_name: str | None = None
    decided_at: datetime | None = None
    calibration_version: int
    snippets: SnippetComparison


class SimilarityReportResponse(BaseModel):
    proposal_id: str
    proposal_title: str
    proposal_domain: str
    uploaded_by_name: str | None = None
    team_id: str | None = None
    team_name: str | None = None
    team_group_label: str | None = None
    supervisor_name: str | None = None
    status: Literal["completed", "pending"]
    run_id: str | None = None
    calibration_version: int = 1
    min_similarity_score_pct: int = 15
    overall_novelty_score: float = Field(default=100.0, ge=0.0, le=100.0)
    max_archive_overlap: float = Field(default=0.0, ge=0.0, le=100.0)
    max_semantic_score: float = Field(default=0.0, ge=0.0, le=1.0)
    max_arch_stack_overlap: float = Field(default=0.0, ge=0.0, le=100.0)
    candidate_count: int = 0
    is_stale: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None
    auto_refreshed: bool = False
    matches: list[SimilarityMatchResponse] = Field(default_factory=list)


class VerdictUpdateRequest(BaseModel):
    assessment: Literal["evolved_lineage", "duplicate_overlap", "distinct"]
    verdict_note: str | None = Field(default=None, max_length=1000)


class CalibrationWeights(BaseModel):
    """10-factor normalized calibration weights (must sum to 1.00 / 100%)."""

    semantic: float = Field(default=0.20, ge=0.0, le=1.0)
    problem_statement: float = Field(default=0.15, ge=0.0, le=1.0)
    proposed_solution: float = Field(default=0.15, ge=0.0, le=1.0)
    objectives: float = Field(default=0.10, ge=0.0, le=1.0)
    research_questions: float = Field(default=0.05, ge=0.0, le=1.0)
    key_features: float = Field(default=0.10, ge=0.0, le=1.0)
    architecture: float = Field(default=0.10, ge=0.0, le=1.0)
    tech_stack: float = Field(default=0.10, ge=0.0, le=1.0)
    datasets_inputs: float = Field(default=0.05, ge=0.0, le=1.0)
    graph_lineage: float = Field(default=0.00, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_sum(self) -> CalibrationWeights:
        total = (
            self.semantic
            + self.problem_statement
            + self.proposed_solution
            + self.objectives
            + self.research_questions
            + self.key_features
            + self.architecture
            + self.tech_stack
            + self.datasets_inputs
            + self.graph_lineage
        )
        if abs(total - 1.0) > 0.005:
            raise ValueError(
                f"Calibration weights must sum to 100% (1.00); received {round(total * 100, 1)}%."
            )
        return self


class CalibrationConfigResponse(BaseModel):
    workspace_id: str
    active_weights: CalibrationWeights
    draft_weights: CalibrationWeights
    version: int
    replay_pending: bool
    graph_lineage_locked: bool = True
    graph_lineage_note: str = "Neo4j disabled (NEO4J_ENABLED=false)"
    tech_stack_note: str = (
        "Normalized Jaccard set overlap (null-safe when omitted from Proposal DNA)."
    )
    flagged_count_current: int = 0
    flagged_count_draft_estimate: int = 0
    updated_at: datetime


class CalibrationApplyResponse(BaseModel):
    config: CalibrationConfigResponse
    replayed_proposals: int
