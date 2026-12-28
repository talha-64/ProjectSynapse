from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import (
    WorkspaceContext,
    get_current_workspace_context,
    get_dna_extractor,
    get_document_parser,
    get_storage_service,
    require_permission,
)
from app.db.session import get_db
from app.models.auth import WorkspaceRole
from app.schemas.proposal import (
    ProposalDetailResponse,
    ProposalListResponse,
    ProposalStatus,
)
from app.services.dna_extractor import DNAExtractionError, ProposalDNAExtractor
from app.services.document_parser import DocumentParseError, DocumentParser
from app.services.ingestion import (
    FileValidationError,
    ProposalIngestionService,
    to_detail_response,
    to_summary_response,
)
from app.services.storage import ObjectStorageService, StorageError

router = APIRouter(prefix="/proposals", tags=["proposals"])


@router.post(
    "/ingest",
    response_model=ProposalDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_proposal(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(require_permission("submit_proposals")),
    settings: Settings = Depends(get_settings),
    storage: ObjectStorageService = Depends(get_storage_service),
    parser: DocumentParser = Depends(get_document_parser),
    extractor: ProposalDNAExtractor = Depends(get_dna_extractor),
) -> ProposalDetailResponse:
    """Upload a PDF/DOCX proposal, persist raw file, parse text, and extract Proposal DNA."""
    file_bytes = await file.read()
    service = ProposalIngestionService(
        settings=settings,
        storage=storage,
        parser=parser,
        extractor=extractor,
    )
    tenant_id = ctx.workspace.slug
    uploaded_by = ctx.user.id
    try:
        proposal = service.ingest_proposal(
            db,
            tenant_id=tenant_id,
            uploaded_by=uploaded_by,
            filename=file.filename or "",
            content_type=file.content_type or "application/octet-stream",
            file_bytes=file_bytes,
            max_upload_size_mb=ctx.workspace.max_upload_size_mb,
        )
    except FileValidationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except DocumentParseError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
    except DNAExtractionError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except StorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Object storage unavailable: {exc}",
        ) from exc

    loaded = ProposalIngestionService.get_proposal(db, tenant_id, proposal.id)
    return to_detail_response(loaded or proposal)


@router.get(
    "/{proposal_id}",
    response_model=ProposalDetailResponse,
)
def get_proposal(
    proposal_id: str,
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
) -> ProposalDetailResponse:
    """Retrieve a single tenant-scoped proposal and its extracted Proposal DNA."""
    owner_filter = (
        ctx.user.id if ctx.role == WorkspaceRole.STUDENT_SUBMITTER else None
    )
    proposal = ProposalIngestionService.get_proposal(
        db,
        ctx.workspace.slug,
        proposal_id,
        uploaded_by=owner_filter,
    )
    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Proposal '{proposal_id}' not found.",
        )
    return to_detail_response(proposal)


@router.get(
    "",
    response_model=ProposalListResponse,
)
def list_proposals(
    status_filter: ProposalStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
) -> ProposalListResponse:
    """List tenant-scoped proposals ordered by newest first (own-team scoped for students)."""
    owner_filter = (
        ctx.user.id if ctx.role == WorkspaceRole.STUDENT_SUBMITTER else None
    )
    items, total = ProposalIngestionService.list_proposals(
        db,
        tenant_id=ctx.workspace.slug,
        status=status_filter,
        uploaded_by=owner_filter,
        limit=limit,
        offset=offset,
    )
    return ProposalListResponse(
        items=[to_summary_response(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )
