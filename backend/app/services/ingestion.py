from __future__ import annotations

import logging
import uuid
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.models.audit import AuditEvent
from app.models.auth import User, Workspace, WorkspaceRole
from app.models.proposal import Proposal, ProposalDNARecord
from app.models.similarity import ProposalEmbedding, SimilarityMatch, SimilarityRun
from app.models.team import Team
from app.schemas.proposal import (
    ProposalDeleteResponse,
    ProposalDetailResponse,
    ProposalStatus,
    ProposalSummaryResponse,
)
from app.schemas.proposal_dna import ProposalDNA
from app.services.dna_extractor import DNAExtractionError, ProposalDNAExtractor
from app.services.document_parser import (
    DocumentParseError,
    DocumentParser,
    compute_sha256,
)
from app.services.embedding_service import EmbeddingService
from app.services.graph_service import GraphService
from app.services.similarity_service import SimilarityService
from app.services.storage import (
    ObjectStorageService,
    StorageError,
    build_proposal_storage_key,
)
from app.services.team_service import TeamService

if TYPE_CHECKING:
    from app.core.deps import WorkspaceContext

logger = logging.getLogger(__name__)


def resolve_proposal_read_scope(
    db: Session, ctx: WorkspaceContext
) -> tuple[list[str] | None, str | None]:
    """Authoritative role/team visibility resolver shared by /proposals/* and /similarity/*.

    - `student_submitter`: team-scoped via accepted workspace team IDs (+ legacy team_id IS NULL).
    - `supervisor`: strictly assigned teams (`team.supervisor_user_id == ctx.user.id`).
    - `faculty_evaluator` / `tenant_admin`: tenant-wide (`(None, None)`).
    """
    if ctx.role == WorkspaceRole.STUDENT_SUBMITTER:
        team_ids = TeamService.get_user_accepted_team_ids(
            db, ctx.workspace.id, ctx.user.id
        )
        return team_ids, ctx.user.id
    if ctx.role == WorkspaceRole.SUPERVISOR:
        assigned_team_ids = TeamService.get_supervisor_assigned_team_ids(
            db, ctx.workspace.id, ctx.user.id
        )
        return assigned_team_ids, None
    return None, None


def get_scoped_proposal(
    db: Session,
    ctx: WorkspaceContext,
    proposal_id: str,
    *,
    allow_supervisor_overlap: bool = True,
) -> Proposal | None:
    """Fetch a single proposal enforcing tenant + role/team visibility scope.

    For `supervisor`, also permits read access to an overlapping target proposal
    within the same workspace if it appears as `target_proposal_id` in a
    `SimilarityMatch` whose `source_proposal_id` belongs to one of the supervisor's
    assigned teams. `student_submitter` remains strictly team-scoped.
    """
    team_ids, legacy_owner_id = resolve_proposal_read_scope(db, ctx)
    proposal = ProposalIngestionService.get_proposal(
        db,
        ctx.workspace.slug,
        proposal_id,
        team_ids=team_ids,
        legacy_owner_id=legacy_owner_id,
    )
    if (
        proposal is None
        and allow_supervisor_overlap
        and ctx.role == WorkspaceRole.SUPERVISOR
        and team_ids
    ):
        overlap_exists = db.execute(
            select(SimilarityMatch.id)
            .join(Proposal, Proposal.id == SimilarityMatch.source_proposal_id)
            .where(
                SimilarityMatch.workspace_id == ctx.workspace.id,
                SimilarityMatch.target_proposal_id == proposal_id,
                Proposal.tenant_id == ctx.workspace.slug,
                Proposal.team_id.in_(team_ids),
            )
            .limit(1)
        ).scalar_one_or_none()
        if overlap_exists is not None:
            proposal = ProposalIngestionService.get_proposal(
                db,
                ctx.workspace.slug,
                proposal_id,
                team_ids=None,
                legacy_owner_id=None,
            )
    return proposal


def hydrate_proposal_attribution(
    db: Session, proposals: list[Proposal]
) -> dict[str, tuple[str | None, str | None, str | None, str | None]]:
    """Batch-resolve (uploaded_by_name, team_name, supervisor_name, team_group_label)."""
    if not proposals:
        return {}

    team_ids = {p.team_id for p in proposals if p.team_id}
    teams_by_id: dict[str, Team] = {}
    if team_ids:
        for t in db.execute(select(Team).where(Team.id.in_(team_ids))).scalars().all():
            teams_by_id[t.id] = t

    user_ids = {p.uploaded_by for p in proposals if p.uploaded_by}
    for t in teams_by_id.values():
        if t.supervisor_user_id:
            user_ids.add(t.supervisor_user_id)

    users_by_id: dict[str, str] = {}
    if user_ids:
        for u in db.execute(select(User).where(User.id.in_(user_ids))).scalars().all():
            users_by_id[u.id] = u.full_name

    result: dict[str, tuple[str | None, str | None, str | None, str | None]] = {}
    for p in proposals:
        team = teams_by_id.get(p.team_id) if p.team_id else None
        uploader_name = users_by_id.get(p.uploaded_by)
        team_name = team.team_name if team else None
        team_group_label = f"Group {team.group_number}" if team else None
        sup_name = (
            users_by_id.get(team.supervisor_user_id)
            if team and team.supervisor_user_id
            else None
        )
        result[p.id] = (uploader_name, team_name, sup_name, team_group_label)
    return result


class FileValidationError(ValueError):
    """Raised when an uploaded file fails extension, size, or emptiness checks."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def to_summary_response(
    proposal: Proposal,
    attribution: tuple[str | None, str | None, str | None, str | None] | None = None,
) -> ProposalSummaryResponse:
    """Map Proposal ORM model to ProposalSummaryResponse."""
    dna_rec = proposal.dna_record
    uploaded_by_name, team_name, supervisor_name, team_group_label = (
        attribution if attribution is not None else (None, None, None, None)
    )
    return ProposalSummaryResponse(
        id=proposal.id,
        tenant_id=proposal.tenant_id,
        uploaded_by=proposal.uploaded_by,
        uploaded_by_name=uploaded_by_name,
        team_id=proposal.team_id,
        team_name=team_name,
        team_group_label=team_group_label,
        supervisor_name=supervisor_name,
        original_filename=proposal.original_filename,
        content_type=proposal.content_type,
        file_size_bytes=proposal.file_size_bytes,
        sha256_hash=proposal.sha256_hash,
        status=proposal.status,
        error_message=proposal.error_message,
        page_count=proposal.page_count,
        title=dna_rec.title if dna_rec else None,
        domain=dna_rec.domain if dna_rec else None,
        created_at=proposal.created_at,
        updated_at=proposal.updated_at,
    )


def to_detail_response(
    proposal: Proposal,
    attribution: tuple[str | None, str | None, str | None, str | None] | None = None,
) -> ProposalDetailResponse:
    """Map Proposal ORM model (with optional DNA) to ProposalDetailResponse."""
    dna_rec = proposal.dna_record
    parsed_dna = (
        ProposalDNA.model_validate(dna_rec.dna_payload) if dna_rec is not None else None
    )
    uploaded_by_name, team_name, supervisor_name, team_group_label = (
        attribution if attribution is not None else (None, None, None, None)
    )
    return ProposalDetailResponse(
        id=proposal.id,
        tenant_id=proposal.tenant_id,
        uploaded_by=proposal.uploaded_by,
        uploaded_by_name=uploaded_by_name,
        team_id=proposal.team_id,
        team_name=team_name,
        team_group_label=team_group_label,
        supervisor_name=supervisor_name,
        original_filename=proposal.original_filename,
        content_type=proposal.content_type,
        file_size_bytes=proposal.file_size_bytes,
        sha256_hash=proposal.sha256_hash,
        status=proposal.status,
        error_message=proposal.error_message,
        page_count=proposal.page_count,
        title=dna_rec.title if dna_rec else None,
        domain=dna_rec.domain if dna_rec else None,
        created_at=proposal.created_at,
        updated_at=proposal.updated_at,
        storage_key=proposal.storage_key,
        dna=parsed_dna,
    )


class ProposalIngestionService:
    """Orchestrates tenant-scoped upload, parsing, DNA extraction, and persistence."""

    def __init__(
        self,
        settings: Settings,
        storage: ObjectStorageService,
        parser: DocumentParser,
        extractor: ProposalDNAExtractor,
    ) -> None:
        self.settings = settings
        self.storage = storage
        self.parser = parser
        self.extractor = extractor

    def _validate_upload(
        self,
        filename: str,
        file_bytes: bytes,
        max_upload_size_mb: int | None = None,
    ) -> None:
        if not filename or not filename.strip():
            raise FileValidationError(
                "Uploaded file must have a valid filename.", status_code=400
            )

        ext = Path(filename).suffix.lower()
        if ext not in self.settings.ALLOWED_EXTENSIONS:
            allowed = ", ".join(self.settings.ALLOWED_EXTENSIONS)
            raise FileValidationError(
                f"Unsupported file extension '{ext or '(none)'}'. Allowed: {allowed}.",
                status_code=415,
            )

        if not file_bytes:
            raise FileValidationError("Uploaded file is empty.", status_code=400)

        effective_limit_mb = max_upload_size_mb or self.settings.MAX_UPLOAD_SIZE_MB
        effective_limit_bytes = effective_limit_mb * 1024 * 1024
        if len(file_bytes) > effective_limit_bytes:
            raise FileValidationError(
                f"File exceeds maximum allowed size of {effective_limit_mb} MB.",
                status_code=413,
            )

    def _find_existing_hash_ids(
        self, db: Session, tenant_id: str, sha256_hash: str
    ) -> list[str]:
        stmt = (
            select(Proposal.id)
            .where(Proposal.tenant_id == tenant_id, Proposal.sha256_hash == sha256_hash)
            .order_by(Proposal.created_at.desc())
            .limit(5)
        )
        return list(db.execute(stmt).scalars().all())

    def ingest_proposal(
        self,
        db: Session,
        *,
        tenant_id: str,
        uploaded_by: str,
        filename: str,
        content_type: str,
        file_bytes: bytes,
        team_id: str | None = None,
        max_upload_size_mb: int | None = None,
    ) -> Proposal:
        self._validate_upload(filename, file_bytes, max_upload_size_mb=max_upload_size_mb)

        sha256_hash = compute_sha256(file_bytes)
        existing_duplicate_ids = self._find_existing_hash_ids(db, tenant_id, sha256_hash)

        proposal_id = str(uuid.uuid4())
        storage_key = build_proposal_storage_key(tenant_id, proposal_id, filename)

        # Step 1: Store raw file in tenant-scoped object storage.
        self.storage.ensure_bucket_exists()
        self.storage.upload_bytes(
            key=storage_key,
            data=file_bytes,
            content_type=content_type or "application/octet-stream",
        )

        # Step 2: Persist Proposal in UPLOADED state.
        proposal = Proposal(
            id=proposal_id,
            tenant_id=tenant_id,
            uploaded_by=uploaded_by,
            team_id=team_id,
            original_filename=Path(filename.replace("\\", "/")).name,
            content_type=content_type or "application/octet-stream",
            file_size_bytes=len(file_bytes),
            sha256_hash=sha256_hash,
            storage_key=storage_key,
            status=ProposalStatus.UPLOADED,
        )
        db.add(proposal)
        db.commit()

        # Step 3: Transition to PARSING and extract text + sections.
        proposal.status = ProposalStatus.PARSING
        db.commit()

        try:
            parsed_doc = self.parser.parse(file_bytes, proposal.original_filename)
            proposal.page_count = parsed_doc.page_count

            # Step 4: Extract validated Proposal DNA.
            dna = self.extractor.extract(parsed_doc)

            # Non-blocking duplicate hash note per tenant (re-uploads remain allowed).
            if existing_duplicate_ids:
                duplicate_note = (
                    f"Duplicate content hash detected within tenant '{tenant_id}': "
                    f"matches {len(existing_duplicate_ids)} prior proposal(s) "
                    f"(latest ID: {existing_duplicate_ids[0]})."
                )
                if duplicate_note not in dna.extraction_metadata.warnings:
                    dna.extraction_metadata.warnings.append(duplicate_note)

            dna_record = ProposalDNARecord(
                proposal_id=proposal.id,
                tenant_id=tenant_id,
                title=dna.title[:512],
                domain=dna.domain[:128],
                dna_payload=dna.model_dump(mode="json"),
                extractor_provider=dna.extraction_metadata.extractor_provider,
                extractor_model=dna.extraction_metadata.extractor_model,
                schema_version=dna.extraction_metadata.schema_version,
            )
            db.add(dna_record)
            proposal.status = ProposalStatus.DNA_EXTRACTED
            proposal.error_message = None
            db.commit()
            db.refresh(proposal)

            # Step 5 (Non-fatal): Generate section embeddings & initial similarity run.
            workspace = db.execute(
                select(Workspace).where(Workspace.slug == tenant_id)
            ).scalar_one_or_none()
            try:
                if workspace is not None:
                    EmbeddingService.embed_proposal(
                        db,
                        workspace_id=workspace.id,
                        proposal_id=proposal.id,
                        dna=dna,
                        settings=self.settings,
                    )
                    SimilarityService.run_similarity_for_proposal(
                        db,
                        workspace=workspace,
                        proposal=proposal,
                        settings=self.settings,
                        ensure_embeddings=False,
                    )
                    SimilarityService.refresh_affected_proposals_for_new_submission(
                        db,
                        workspace=workspace,
                        new_proposal=proposal,
                        settings=self.settings,
                    )
                    db.commit()
            except Exception as exc:  # noqa: BLE001
                db.rollback()
                logger.warning(
                    "Non-fatal embedding/similarity error for proposal %s: %s",
                    proposal.id,
                    exc,
                )

            # Step 6 (Non-fatal): Project Proposal/Team/Domain/TechStack into Neo4j if enabled.
            if workspace is not None:
                GraphService.sync_proposal_nonfatal(
                    db,
                    workspace_id=workspace.id,
                    proposal=proposal,
                    dna=dna,
                    settings=self.settings,
                )

            return proposal

        except (DocumentParseError, DNAExtractionError) as exc:
            proposal.status = ProposalStatus.FAILED
            proposal.error_message = str(exc)[:1000]
            db.commit()
            raise
        except StorageError:
            proposal.status = ProposalStatus.FAILED
            proposal.error_message = "Object storage operation failed."
            db.commit()
            raise

    @staticmethod
    def _build_scope_filters(
        tenant_id: str,
        *,
        team_ids: list[str] | None = None,
        legacy_owner_id: str | None = None,
        status: ProposalStatus | None = None,
    ) -> list:
        filters = [Proposal.tenant_id == tenant_id]
        if status is not None:
            filters.append(Proposal.status == status)
        if team_ids is not None:
            if legacy_owner_id is not None:
                if team_ids:
                    filters.append(
                        or_(
                            Proposal.team_id.in_(team_ids),
                            (
                                Proposal.team_id.is_(None)
                                & (Proposal.uploaded_by == legacy_owner_id)
                            ),
                        )
                    )
                else:
                    filters.append(
                        Proposal.team_id.is_(None) & (Proposal.uploaded_by == legacy_owner_id)
                    )
            else:
                if team_ids:
                    filters.append(Proposal.team_id.in_(team_ids))
                else:
                    # Explicitly match zero rows when supervisor has no assigned teams.
                    filters.append(Proposal.id == "__no_assigned_teams__")
        return filters

    @classmethod
    def get_proposal(
        cls,
        db: Session,
        tenant_id: str,
        proposal_id: str,
        *,
        team_ids: list[str] | None = None,
        legacy_owner_id: str | None = None,
    ) -> Proposal | None:
        filters = cls._build_scope_filters(
            tenant_id, team_ids=team_ids, legacy_owner_id=legacy_owner_id
        )
        filters.append(Proposal.id == proposal_id)
        stmt = (
            select(Proposal)
            .options(joinedload(Proposal.dna_record))
            .where(*filters)
        )
        return db.execute(stmt).scalar_one_or_none()

    @classmethod
    def list_proposals(
        cls,
        db: Session,
        tenant_id: str,
        *,
        status: ProposalStatus | None = None,
        team_ids: list[str] | None = None,
        legacy_owner_id: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Proposal], int]:
        base_filter = cls._build_scope_filters(
            tenant_id,
            team_ids=team_ids,
            legacy_owner_id=legacy_owner_id,
            status=status,
        )

        total_stmt = select(func.count(Proposal.id)).where(*base_filter)
        total = int(db.execute(total_stmt).scalar_one())

        items_stmt = (
            select(Proposal)
            .options(joinedload(Proposal.dna_record))
            .where(*base_filter)
            .order_by(Proposal.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = list(db.execute(items_stmt).scalars().all())
        return items, total

    @classmethod
    def delete_proposal(
        cls,
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        actor_role: WorkspaceRole,
        proposal_id: str,
        storage: ObjectStorageService,
        settings: Settings,
        reason: str | None = None,
    ) -> ProposalDeleteResponse | None:
        """Delete a proposal with DB cascade, audit, MinIO/Neo4j cleanup & peer refresh."""
        proposal = (
            db.execute(
                select(Proposal)
                .options(joinedload(Proposal.dna_record))
                .where(
                    Proposal.id == proposal_id,
                    Proposal.tenant_id == workspace.slug,
                )
            )
            .scalar_one_or_none()
        )
        if proposal is None:
            return None

        proposal_title = (
            proposal.dna_record.title
            if proposal.dna_record is not None
            else proposal.original_filename
        )
        storage_key = proposal.storage_key
        team_id = proposal.team_id
        original_filename = proposal.original_filename

        # Capture affected peer proposals in this workspace before deleting matches
        refresh_limit = max(0, int(settings.SIMILARITY_AUTO_REFRESH_LIMIT))
        affected_peer_ids: list[str] = []
        if refresh_limit > 0:
            affected_peer_ids = list(
                db.execute(
                    select(SimilarityMatch.source_proposal_id)
                    .where(
                        SimilarityMatch.workspace_id == workspace.id,
                        SimilarityMatch.target_proposal_id == proposal.id,
                        SimilarityMatch.source_proposal_id != proposal.id,
                    )
                    .distinct()
                    .limit(refresh_limit)
                )
                .scalars()
                .all()
            )

        # Explicit FK-safe cascade deletion inside transaction
        db.execute(
            delete(SimilarityMatch).where(
                or_(
                    SimilarityMatch.source_proposal_id == proposal.id,
                    SimilarityMatch.target_proposal_id == proposal.id,
                )
            )
        )
        db.execute(
            delete(SimilarityRun).where(
                SimilarityRun.source_proposal_id == proposal.id
            )
        )
        db.execute(
            delete(ProposalEmbedding).where(
                ProposalEmbedding.proposal_id == proposal.id
            )
        )
        db.execute(
            delete(ProposalDNARecord).where(
                ProposalDNARecord.proposal_id == proposal.id
            )
        )
        db.execute(delete(Proposal).where(Proposal.id == proposal.id))

        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="proposal_deleted",
                target_type="proposal",
                target_id=proposal_id,
                metadata_json={
                    "title": proposal_title,
                    "original_filename": original_filename,
                    "team_id": team_id,
                    "actor_role": actor_role.value,
                    "reason": (reason or "").strip() or None,
                },
            )
        )
        db.commit()

        # Non-fatal external cleanups (MinIO object + Neo4j node/edges)
        storage_deleted = False
        try:
            storage_deleted = bool(storage.delete_object(storage_key))
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Non-fatal object storage delete failed for proposal %s: %s",
                proposal_id,
                exc,
            )

        graph_deleted = GraphService.delete_proposal_nonfatal(
            workspace_id=workspace.id,
            proposal_id=proposal_id,
            settings=settings,
        )

        # Bounded similarity refresh for previously matched peers so novelty stays accurate
        refreshed_peer_count = 0
        if affected_peer_ids:
            peers = list(
                db.execute(
                    select(Proposal).where(
                        Proposal.id.in_(affected_peer_ids),
                        Proposal.tenant_id == workspace.slug,
                        Proposal.status == ProposalStatus.DNA_EXTRACTED,
                    )
                )
                .scalars()
                .all()
            )
            for peer in peers:
                try:
                    with db.begin_nested():
                        SimilarityService.run_similarity_for_proposal(
                            db,
                            workspace=workspace,
                            proposal=peer,
                            settings=settings,
                            ensure_embeddings=False,
                        )
                    refreshed_peer_count += 1
                except Exception:  # noqa: BLE001
                    continue
            if refreshed_peer_count > 0:
                db.commit()

        return ProposalDeleteResponse(
            deleted_proposal_id=proposal_id,
            refreshed_peer_count=refreshed_peer_count,
            storage_deleted=storage_deleted,
            graph_deleted=graph_deleted,
        )
