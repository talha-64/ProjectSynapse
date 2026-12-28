from __future__ import annotations

import uuid
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.models.proposal import Proposal, ProposalDNARecord
from app.schemas.proposal import (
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
from app.services.storage import (
    ObjectStorageService,
    StorageError,
    build_proposal_storage_key,
)


class FileValidationError(ValueError):
    """Raised when an uploaded file fails extension, size, or emptiness checks."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def to_summary_response(proposal: Proposal) -> ProposalSummaryResponse:
    """Map Proposal ORM model to ProposalSummaryResponse."""
    dna_rec = proposal.dna_record
    return ProposalSummaryResponse(
        id=proposal.id,
        tenant_id=proposal.tenant_id,
        uploaded_by=proposal.uploaded_by,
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


def to_detail_response(proposal: Proposal) -> ProposalDetailResponse:
    """Map Proposal ORM model (with optional DNA) to ProposalDetailResponse."""
    dna_rec = proposal.dna_record
    parsed_dna = (
        ProposalDNA.model_validate(dna_rec.dna_payload) if dna_rec is not None else None
    )
    return ProposalDetailResponse(
        id=proposal.id,
        tenant_id=proposal.tenant_id,
        uploaded_by=proposal.uploaded_by,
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
    def get_proposal(
        db: Session,
        tenant_id: str,
        proposal_id: str,
        *,
        uploaded_by: str | None = None,
    ) -> Proposal | None:
        filters = [Proposal.id == proposal_id, Proposal.tenant_id == tenant_id]
        if uploaded_by is not None:
            filters.append(Proposal.uploaded_by == uploaded_by)
        stmt = (
            select(Proposal)
            .options(joinedload(Proposal.dna_record))
            .where(*filters)
        )
        return db.execute(stmt).scalar_one_or_none()

    @staticmethod
    def list_proposals(
        db: Session,
        tenant_id: str,
        *,
        status: ProposalStatus | None = None,
        uploaded_by: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Proposal], int]:
        base_filter = [Proposal.tenant_id == tenant_id]
        if status is not None:
            base_filter.append(Proposal.status == status)
        if uploaded_by is not None:
            base_filter.append(Proposal.uploaded_by == uploaded_by)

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
