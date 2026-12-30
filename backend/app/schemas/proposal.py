from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict

from app.schemas.proposal_dna import ProposalDNA


class ProposalStatus(str, Enum):
    """Lifecycle states for a proposal in the ingestion & DNA pipeline."""

    UPLOADED = "UPLOADED"
    PARSING = "PARSING"
    DNA_EXTRACTED = "DNA_EXTRACTED"
    FAILED = "FAILED"


class ProposalSummaryResponse(BaseModel):
    """Compact representation of a proposal for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    tenant_id: str
    uploaded_by: str
    uploaded_by_name: str | None = None
    team_id: str | None = None
    team_name: str | None = None
    team_group_label: str | None = None
    supervisor_name: str | None = None
    original_filename: str
    content_type: str
    file_size_bytes: int
    sha256_hash: str
    status: ProposalStatus
    error_message: str | None = None
    page_count: int | None = None
    title: str | None = None
    domain: str | None = None
    created_at: datetime
    updated_at: datetime


class ProposalDetailResponse(ProposalSummaryResponse):
    """Full proposal record including object storage key and extracted ProposalDNA."""

    storage_key: str
    dna: ProposalDNA | None = None


class ProposalListResponse(BaseModel):
    """Paginated list of tenant-scoped proposals."""

    items: list[ProposalSummaryResponse]
    total: int
    limit: int
    offset: int


class ProposalDeleteResponse(BaseModel):
    """Result of deleting a proposal and refreshing affected peers."""

    deleted_proposal_id: str
    refreshed_peer_count: int = 0
    storage_deleted: bool = False
    graph_deleted: bool = False
