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
    semantic_score: float = Field(ge=0.0, le=1.0)
    problem_score: float = Field(ge=0.0, le=1.0)
    architecture_score: float = Field(ge=0.0, le=1.0)
    tech_stack_score: float = Field(ge=0.0, le=1.0)
    graph_lineage_score: float = Field(default=0.0, ge=0.0, le=1.0)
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
    semantic: float = Field(default=0.40, ge=0.0, le=1.0)
    problem: float = Field(default=0.30, ge=0.0, le=1.0)
    architecture: float = Field(default=0.30, ge=0.0, le=1.0)
    tech_stack: float = Field(default=0.0, ge=0.0, le=1.0)
    graph_lineage: float = Field(default=0.0, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def validate_sum_and_graph_lock(self) -> CalibrationWeights:
        if self.graph_lineage > 0.0:
            raise ValueError(
                "graph_lineage weight is locked at 0% until Neo4j (Slice 3) is enabled."
            )
        total = (
            self.semantic
            + self.problem
            + self.architecture
            + self.tech_stack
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
    graph_lineage_note: str = "Pending Neo4j (Slice 3)"
    tech_stack_note: str = (
        "Separate normalized Jaccard factor (0% default; adjustable independently of Architecture)."
    )
    flagged_count_current: int = 0
    flagged_count_draft_estimate: int = 0
    updated_at: datetime


class CalibrationApplyResponse(BaseModel):
    config: CalibrationConfigResponse
    replayed_proposals: int
