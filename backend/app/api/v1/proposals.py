from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import (
    WorkspaceContext,
    get_current_workspace_context,
    get_dna_extractor,
    get_document_parser,
    get_storage_service,
    require_permission,
    require_roles,
)
from app.db.session import get_db
from app.models.auth import WorkspaceRole
from app.models.team import Team
from app.schemas.proposal import (
    ProposalDeleteResponse,
    ProposalDetailResponse,
    ProposalListResponse,
    ProposalStatus,
)
from app.services.dna_extractor import DNAExtractionError, ProposalDNAExtractor
from app.services.document_parser import DocumentParseError, DocumentParser
from app.services.ingestion import (
    FileValidationError,
    ProposalIngestionService,
    get_scoped_proposal,
    hydrate_proposal_attribution,
    resolve_proposal_read_scope,
    to_detail_response,
    to_summary_response,
)
from app.services.storage import ObjectStorageService, StorageError
from app.services.team_service import TeamService

router = APIRouter(prefix="/proposals", tags=["proposals"])


@router.post(
    "/ingest",
    response_model=ProposalDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
async def ingest_proposal(
    file: UploadFile = File(...),
    team_id: str | None = Form(default=None),
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(require_permission("submit_proposals")),
    settings: Settings = Depends(get_settings),
    storage: ObjectStorageService = Depends(get_storage_service),
    parser: DocumentParser = Depends(get_document_parser),
    extractor: ProposalDNAExtractor = Depends(get_dna_extractor),
) -> ProposalDetailResponse:
    """Upload a PDF/DOCX proposal.

    Hard Supervisor Upload Gate:
    - `student_submitter` MUST belong to an active workspace team with an assigned
      `supervisor_user_id`; otherwise returns `409 Conflict` (`TEAM_REQUIRED` /
      `SUPERVISOR_REQUIRED`).
    - `tenant_admin` may optionally supply `team_id` within the active workspace.
    """
    resolved_team_id: str | None = None

    if ctx.role == WorkspaceRole.STUDENT_SUBMITTER:
        team = TeamService.get_user_active_team(db, ctx.workspace.id, ctx.user.id)
        if team is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "TEAM_REQUIRED",
                    "message": (
                        "You must create or join a team before uploading a proposal."
                    ),
                },
            )
        if team.supervisor_user_id is None and not settings.is_supervisor_upload_gate_bypassed:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={
                    "code": "SUPERVISOR_REQUIRED",
                    "message": (
                        "A supervisor must be assigned by the FYP Convener or Tenant Admin "
                        "before your team can upload a proposal."
                    ),
                },
            )
        resolved_team_id = team.id
    elif team_id:
        team_row = db.execute(
            select(Team).where(Team.id == team_id, Team.workspace_id == ctx.workspace.id)
        ).scalar_one_or_none()
        if team_row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Specified team not found in active workspace.",
            )
        resolved_team_id = team_row.id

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
            team_id=resolved_team_id,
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
    target = loaded or proposal
    attr_map = hydrate_proposal_attribution(db, [target])
    return to_detail_response(target, attr_map.get(target.id))


@router.get(
    "/{proposal_id}",
    response_model=ProposalDetailResponse,
)
def get_proposal(
    proposal_id: str,
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
) -> ProposalDetailResponse:
    """Retrieve a single tenant-scoped and role-scoped proposal with Proposal DNA."""
    proposal = get_scoped_proposal(db, ctx, proposal_id)
    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Proposal '{proposal_id}' not found.",
        )
    attr_map = hydrate_proposal_attribution(db, [proposal])
    return to_detail_response(proposal, attr_map.get(proposal.id))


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
    """List tenant-scoped proposals ordered by newest first (team/role scoped)."""
    team_ids, legacy_owner_id = resolve_proposal_read_scope(db, ctx)
    items, total = ProposalIngestionService.list_proposals(
        db,
        tenant_id=ctx.workspace.slug,
        status=status_filter,
        team_ids=team_ids,
        legacy_owner_id=legacy_owner_id,
        limit=limit,
        offset=offset,
    )
    attr_map = hydrate_proposal_attribution(db, items)
    return ProposalListResponse(
        items=[to_summary_response(item, attr_map.get(item.id)) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.delete(
    "/{proposal_id}",
    response_model=ProposalDeleteResponse,
)
def delete_proposal(
    proposal_id: str,
    reason: str | None = Query(default=None, max_length=500),
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(
        require_roles(WorkspaceRole.TENANT_ADMIN, WorkspaceRole.FACULTY_EVALUATOR)
    ),
    settings: Settings = Depends(get_settings),
    storage: ObjectStorageService = Depends(get_storage_service),
) -> ProposalDeleteResponse:
    """Delete a proposal and cascade DNA/embeddings/similarity/MinIO/Neo4j (Admin & Evaluator)."""
    result = ProposalIngestionService.delete_proposal(
        db,
        workspace=ctx.workspace,
        actor=ctx.user,
        actor_role=ctx.role,
        proposal_id=proposal_id,
        storage=storage,
        settings=settings,
        reason=reason,
    )
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Proposal '{proposal_id}' not found.",
        )
    return result
