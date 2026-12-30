from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import WorkspaceContext, get_current_workspace_context, require_roles
from app.db.session import get_db
from app.models.auth import WorkspaceRole
from app.schemas.similarity import (
    CalibrationApplyResponse,
    CalibrationConfigResponse,
    CalibrationWeights,
    SimilarityMatchResponse,
    SimilarityReportResponse,
    VerdictUpdateRequest,
)
from app.services.ingestion import get_scoped_proposal
from app.services.similarity_service import SimilarityService

router = APIRouter(tags=["similarity"])


def _load_scoped_proposal(db: Session, ctx: WorkspaceContext, proposal_id: str):
    proposal = get_scoped_proposal(db, ctx, proposal_id)
    if proposal is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Proposal '{proposal_id}' not found.",
        )
    return proposal


@router.get(
    "/similarity/proposals/{proposal_id}",
    response_model=SimilarityReportResponse,
)
def get_proposal_similarity(
    proposal_id: str,
    auto_compute: bool = Query(default=True),
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
    settings: Settings = Depends(get_settings),
) -> SimilarityReportResponse:
    """Return role- and team-scoped multi-factor similarity report for a proposal."""
    proposal = _load_scoped_proposal(db, ctx, proposal_id)
    return SimilarityService.get_latest_report(
        db,
        workspace=ctx.workspace,
        proposal=proposal,
        settings=settings,
        auto_compute=auto_compute,
    )


@router.post(
    "/similarity/proposals/{proposal_id}/run",
    response_model=SimilarityReportResponse,
)
def run_proposal_similarity(
    proposal_id: str,
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
    settings: Settings = Depends(get_settings),
) -> SimilarityReportResponse:
    """Embed (if needed) and recompute multi-factor similarity for a proposal."""
    proposal = _load_scoped_proposal(db, ctx, proposal_id)
    try:
        SimilarityService.run_similarity_for_proposal(
            db,
            workspace=ctx.workspace,
            proposal=proposal,
            settings=settings,
            ensure_embeddings=True,
        )
        db.commit()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return SimilarityService.get_latest_report(
        db,
        workspace=ctx.workspace,
        proposal=proposal,
        settings=settings,
        auto_compute=False,
    )


@router.patch(
    "/similarity/matches/{match_id}/verdict",
    response_model=SimilarityMatchResponse,
)
def update_match_verdict(
    match_id: str,
    payload: VerdictUpdateRequest,
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(
        require_roles(WorkspaceRole.FACULTY_EVALUATOR, WorkspaceRole.TENANT_ADMIN)
    ),
    settings: Settings = Depends(get_settings),
) -> SimilarityMatchResponse:
    """Persist an evaluator or admin verdict on a similarity match and record AuditEvent."""
    updated = SimilarityService.update_match_verdict(
        db,
        workspace=ctx.workspace,
        match_id=match_id,
        actor=ctx.user,
        assessment=payload.assessment,
        verdict_note=payload.verdict_note,
        settings=settings,
    )
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Similarity match '{match_id}' not found.",
        )
    return updated


@router.get(
    "/workspaces/current/calibration",
    response_model=CalibrationConfigResponse,
)
def get_workspace_calibration(
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
    settings: Settings = Depends(get_settings),
) -> CalibrationConfigResponse:
    """Return active and draft 10-factor calibration weights for the current workspace."""
    cfg = SimilarityService.get_or_create_calibration(db, ctx.workspace.id)
    db.commit()
    return SimilarityService.serialize_calibration(db, cfg, settings=settings)


@router.patch(
    "/workspaces/current/calibration/draft",
    response_model=CalibrationConfigResponse,
)
def update_workspace_calibration_draft(
    payload: CalibrationWeights,
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(
        require_roles(WorkspaceRole.FACULTY_EVALUATOR, WorkspaceRole.TENANT_ADMIN)
    ),
    settings: Settings = Depends(get_settings),
) -> CalibrationConfigResponse:
    """Save validated 10-factor draft weights (sum=100%) and set replay_pending."""
    try:
        return SimilarityService.update_calibration_draft(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            weights=payload,
            settings=settings,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post(
    "/workspaces/current/calibration/apply",
    response_model=CalibrationApplyResponse,
)
def apply_workspace_calibration(
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(
        require_roles(WorkspaceRole.FACULTY_EVALUATOR, WorkspaceRole.TENANT_ADMIN)
    ),
    settings: Settings = Depends(get_settings),
) -> CalibrationApplyResponse:
    """Promote draft weights to active, replay workspace similarity scores, and clear pending."""
    try:
        return SimilarityService.apply_calibration_and_replay(
            db,
            workspace=ctx.workspace,
            actor=ctx.user,
            settings=settings,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
