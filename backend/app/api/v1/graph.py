from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import WorkspaceContext, get_current_workspace_context, require_roles
from app.db.session import get_db
from app.models.auth import WorkspaceRole
from app.schemas.graph import GraphLineageResponse, GraphSyncResponse
from app.services.graph_service import GraphService

router = APIRouter(prefix="/graph", tags=["graph"])


@router.get(
    "/lineage",
    response_model=GraphLineageResponse,
)
def get_lineage_graph(
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(get_current_workspace_context),
    settings: Settings = Depends(get_settings),
) -> GraphLineageResponse:
    """Return role- and team-scoped knowledge graph & :EVOLVED_FROM lineage."""
    return GraphService.get_scoped_lineage_graph(db, ctx=ctx, settings=settings)


@router.post(
    "/sync",
    response_model=GraphSyncResponse,
)
def sync_workspace_graph(
    db: Session = Depends(get_db),
    ctx: WorkspaceContext = Depends(require_roles(WorkspaceRole.TENANT_ADMIN)),
    settings: Settings = Depends(get_settings),
) -> GraphSyncResponse:
    """Idempotently sync workspace proposals and verified :EVOLVED_FROM edges to Neo4j."""
    return GraphService.sync_workspace_to_neo4j(
        db, workspace=ctx.workspace, settings=settings
    )
