from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class GraphProposalNode(BaseModel):
    """Proposal node projected into the lineage graph."""

    id: str
    title: str
    domain: str
    team_id: str | None = None
    team_name: str | None = None
    uploaded_by_name: str | None = None
    supervisor_name: str | None = None
    tech_stack: list[str] = Field(default_factory=list)
    is_ancestor_only: bool = False
    created_at: datetime | None = None


class GraphLineageEdge(BaseModel):
    """Directed :EVOLVED_FROM edge derived from a verified evaluator/admin verdict."""

    id: str
    source_proposal_id: str
    source_title: str
    target_proposal_id: str
    target_title: str
    relationship: Literal[":EVOLVED_FROM"] = ":EVOLVED_FROM"
    composite_score: float = Field(ge=0.0, le=1.0)
    shared_stack: list[str] = Field(default_factory=list)
    verdict_note: str | None = None
    decided_by_name: str | None = None
    decided_at: datetime | None = None


class GraphDomainBucket(BaseModel):
    """Domain distribution bucket across visible graph proposals."""

    domain: str
    proposal_count: int = Field(ge=0)


class GraphSummaryCounts(BaseModel):
    """Top-level counts for the visible graph slice."""

    proposal_nodes: int = Field(ge=0)
    team_nodes: int = Field(ge=0)
    tech_stack_nodes: int = Field(ge=0)
    domain_nodes: int = Field(ge=0)
    evolved_from_edges: int = Field(ge=0)


class GraphLineageResponse(BaseModel):
    """Scoped knowledge graph & lineage response (Neo4j live or PostgreSQL fallback)."""

    workspace_id: str
    graph_source: Literal["neo4j", "postgres_fallback"]
    neo4j_enabled: bool
    neo4j_status: Literal["connected", "disabled", "unavailable"]
    status_message: str | None = None
    counts: GraphSummaryCounts
    nodes: list[GraphProposalNode] = Field(default_factory=list)
    edges: list[GraphLineageEdge] = Field(default_factory=list)
    domains: list[GraphDomainBucket] = Field(default_factory=list)


class GraphSyncResponse(BaseModel):
    """Result of an admin-triggered idempotent workspace sync to Neo4j."""

    neo4j_status: Literal["connected", "disabled", "unavailable"]
    synced_proposals: int = 0
    synced_edges: int = 0
    message: str
