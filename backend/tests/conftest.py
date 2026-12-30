from __future__ import annotations

import io
from collections.abc import Generator

import docx
import fitz
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, get_settings
from app.core.deps import get_dna_extractor, get_storage_service
from app.core.rate_limit import auth_rate_limiter
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import create_app
from app.models.auth import User, Workspace, WorkspaceMembership, WorkspaceRole
from app.models.team import (
    Team,
    TeamInviteStatus,
    TeamMember,
    TeamMemberRole,
    TeamStatus,
)
from app.services.dna_extractor import MockDNAExtractor
from app.services.storage import InMemoryStorageService


def make_fyp_proposal_pdf_bytes() -> bytes:
    """Create a realistic 6-page academic/FYP proposal PDF via PyMuPDF."""
    doc = fitz.open()

    rect = fitz.Rect(50, 50, 545, 780)

    # Page 1: Cover Page
    p1 = doc.new_page()
    p1.insert_textbox(
        rect,
        (
            "Department of Computer Science\n"
            "Final Year Project Proposal\n\n"
            "Project Title: Synapse Proposal Intelligence & Novelty Analysis Platform\n\n"
            "Submitted by:\n"
            "1. Ayesha Khan (21F-1042)\n"
            "2. Bilal Ahmed (21F-1088)\n"
            "3. Sara Malik (21F-1120)\n\n"
            "Supervised by: Dr. Tariq Mahmood\n"
            "Session: 2022-2026\n"
        ),
        fontsize=11,
    )

    # Page 2: Table of Contents (boilerplate to skip)
    p2 = doc.new_page()
    p2.insert_textbox(
        rect,
        (
            "Table of Contents\n\n"
            "1. Abstract ................................. 3\n"
            "2. Introduction ............................. 3\n"
            "3. Problem Statement ........................ 4\n"
            "4. Research Questions ....................... 4\n"
            "5. Objectives ............................... 4\n"
            "6. Methodology .............................. 5\n"
            "7. Testing and Results ...................... 5\n"
            "8. Gantt Chart .............................. 5\n"
            "Declaration ................................. 6\n"
        ),
        fontsize=11,
    )

    # Page 3: Abstract & Introduction (no standalone "Proposed Solution" heading)
    p3 = doc.new_page()
    p3.insert_textbox(
        rect,
        (
            "1. Abstract\n"
            "Universities evaluate hundreds of Final Year Project proposals each year without "
            "automated novelty detection. We propose a multi-tenant Proposal Intelligence "
            "Platform that ingests PDF and DOCX documents, extracts structured Proposal DNA "
            "using LLMs and Pydantic schemas, and enables semantic novelty analysis.\n\n"
            "2. Introduction\n"
            "Academic departments struggle to track recurring project ideas across cohorts. "
            "Our proposed platform builds an automated ingestion pipeline with FastAPI, React, "
            "PostgreSQL, pgvector, and MinIO to standardize proposal review workflows.\n"
        ),
        fontsize=11,
    )

    # Page 4: Problem Statement, Research Questions, Objectives
    p4 = doc.new_page()
    p4.insert_textbox(
        rect,
        (
            "3. Problem Statement\n"
            "Manual screening of student project proposals is slow, inconsistent, and fails to "
            "detect duplicate or incrementally copied ideas from previous academic sessions.\n\n"
            "4. Research Questions\n"
            "- RQ1: How accurately can structured Proposal DNA be extracted from "
            "heterogeneous academic templates?\n"
            "- RQ2: Does multi-factor semantic and structural comparison improve "
            "novelty detection precision?\n\n"
            "5. Objectives\n"
            "1. Build a tenant-isolated document ingestion pipeline supporting "
            "PDF and DOCX proposals.\n"
            "2. Extract strictly validated Proposal DNA covering objectives, "
            "methodology, and tech stack.\n"
            "3. Provide an interactive web portal for faculty reviewers to "
            "inspect extracted DNA.\n"
        ),
        fontsize=11,
    )

    # Page 5: Methodology, Testing & Results, Gantt Chart
    p5 = doc.new_page()
    p5.insert_textbox(
        rect,
        (
            "6. Methodology\n"
            "The system architecture combines a FastAPI backend, PyMuPDF parser, PostgreSQL "
            "database, and MinIO object storage. Documents are hashed via SHA-256, segmented "
            "into canonical sections, and processed into validated JSON DNA payloads.\n"
            "- Tenant-scoped object storage for raw proposal archives.\n"
            "- Deterministic offline extractor and provider-agnostic LLM adapter.\n"
            "Evaluation uses a curated university proposal dataset of 120 anonymized "
            "FYP documents.\n\n"
            "7. Testing\n"
            "Automated pytest suites verify parser accuracy, schema strictness, and "
            "tenant isolation.\n\n"
            "8. Gantt Chart\n"
            "Weeks 1-4: Ingestion Core. Weeks 5-10: Similarity Engine. "
            "Weeks 11-16: Pilot Testing.\n"
        ),
        fontsize=11,
    )

    # Page 6: Trailing Declaration / Sign-off (boilerplate to skip)
    p6 = doc.new_page()
    p6.insert_textbox(
        rect,
        (
            "Declaration\n\n"
            "We hereby declare that this Final Year Project proposal is our original work.\n"
            "Anti-Plagiarism Undertaking signed by all group members.\n\n"
            "Student Signature: ____________________\n"
            "Supervisor Signature: _________________\n"
            "Certificate of Approval — Internal Examiner\n"
        ),
        fontsize=11,
    )

    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def make_fyp_proposal_docx_bytes() -> bytes:
    """Create a realistic FYP proposal DOCX with a cover table and numbered sections."""
    document = docx.Document()
    document.add_heading("Smart Campus Energy Forecasting System", level=0)
    document.add_paragraph("Department of Electrical & Computer Engineering")
    document.add_paragraph("Final Year Project Proposal")

    table = document.add_table(rows=4, cols=2)
    rows = [
        ("Student Name", "Roll No"),
        ("Hamza Raza", "21F-2011"),
        ("Zainab Noor", "21F-2044"),
        ("Supervisor", "Dr. Nadia Hussain"),
    ]
    for idx, (col1, col2) in enumerate(rows):
        table.rows[idx].cells[0].text = col1
        table.rows[idx].cells[1].text = col2
    document.add_paragraph("Session: 2022-2026")

    document.add_heading("Table of Contents", level=1)
    document.add_paragraph("1. Abstract ................................... 2")
    document.add_paragraph("2. Problem Statement .......................... 3")

    document.add_heading("1. Abstract", level=1)
    document.add_paragraph(
        "This proposal presents an IoT and Machine Learning platform using Python, PyTorch, "
        "FastAPI, and PostgreSQL to forecast campus building energy consumption from "
        "smart meter telemetry."
    )

    document.add_heading("2. Problem Statement", level=1)
    document.add_paragraph(
        "University campuses lack granular real-time energy forecasting, "
        "resulting in peak demand surcharges."
    )

    document.add_heading("3. Objectives", level=1)
    document.add_paragraph("- Collect hourly smart meter sensor data across 12 campus buildings.")
    document.add_paragraph("- Train time-series deep learning models with <8% MAPE.")

    document.add_heading("4. Methodology", level=1)
    document.add_paragraph(
        "Sensor telemetry streams via MQTT into a FastAPI ingestion service backed by PostgreSQL "
        "and Docker containers. We benchmark on a 24-month campus energy dataset."
    )

    document.add_heading("Declaration", level=1)
    document.add_paragraph(
        "We hereby declare that this work is original. Supervisor Signature: ______"
    )

    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def make_image_only_pdf_bytes() -> bytes:
    """Create a 1-page PDF containing only vector graphics and zero text."""
    doc = fitz.open()
    page = doc.new_page()
    page.draw_rect(fitz.Rect(50, 50, 300, 300), color=(0, 0, 1), fill=(0.9, 0.9, 1))
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def memory_storage() -> InMemoryStorageService:
    return InMemoryStorageService(bucket="test-synapse-proposals")


TEST_SETTINGS = Settings(
    _env_file=None,
    APP_ENV="test",
    DNA_EXTRACTOR_PROVIDER="mock",
    ALLOW_DEV_HEADER_AUTH=False,
    ALLOW_UPLOAD_WITHOUT_SUPERVISOR=False,
)


@pytest.fixture()
def client(
    db_session: Session, memory_storage: InMemoryStorageService
) -> Generator[TestClient, None, None]:
    auth_rate_limiter.reset()
    app = create_app()

    def _override_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_settings] = lambda: TEST_SETTINGS
    app.dependency_overrides[get_storage_service] = lambda: memory_storage
    app.dependency_overrides[get_dna_extractor] = lambda: MockDNAExtractor()

    with TestClient(app) as test_client:
        yield test_client


def create_authenticated_headers(
    db: Session,
    *,
    email: str,
    full_name: str,
    workspace_slug: str,
    role: WorkspaceRole = WorkspaceRole.STUDENT_SUBMITTER,
    is_convener: bool = False,
    must_change_password: bool = False,
    max_upload_size_mb: int = 50,
) -> tuple[dict[str, str], User, Workspace]:
    """Seed a User + Workspace + WorkspaceMembership and return Bearer auth headers."""
    workspace = db.query(Workspace).filter(Workspace.slug == workspace_slug).first()
    if workspace is None:
        workspace = Workspace(
            slug=workspace_slug,
            name=f"{workspace_slug} Workspace",
            description="Test tenant workspace",
            max_upload_size_mb=max_upload_size_mb,
            min_similarity_score_pct=15,
            min_team_size=2,
            max_team_size=4,
        )
        db.add(workspace)
        db.flush()

    user = db.query(User).filter(User.email == email).first()
    if user is None:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password("test-strong-passphrase-2026"),
            is_active=True,
            must_change_password=must_change_password,
        )
        db.add(user)
        db.flush()

    existing_membership = (
        db.query(WorkspaceMembership)
        .filter(
            WorkspaceMembership.user_id == user.id,
            WorkspaceMembership.workspace_id == workspace.id,
        )
        .first()
    )
    if existing_membership is None:
        db.add(
            WorkspaceMembership(
                user_id=user.id,
                workspace_id=workspace.id,
                role=role,
                is_convener=is_convener,
            )
        )
    db.commit()

    token = create_access_token(
        user_id=user.id,
        email=user.email,
        workspace_id=workspace.id,
        workspace_slug=workspace.slug,
        role=role,
        is_convener=is_convener,
        settings=TEST_SETTINGS,
    )
    return {"Authorization": f"Bearer {token}"}, user, workspace


def create_active_team(
    db: Session,
    *,
    workspace: Workspace,
    lead: User,
    supervisor: User | None,
    team_name: str = "Test Team",
    extra_members: list[User] | None = None,
    join_code: str | None = None,
) -> Team:
    """Seed a team (Active when supervisor is provided, else Forming/Awaiting)."""
    from app.services.team_service import TeamService

    cohort = workspace.active_fyp_tenure or "Fall 2026"
    group_number = TeamService._allocate_next_group_number(db, workspace.id, cohort)
    team = Team(
        workspace_id=workspace.id,
        team_name=team_name,
        cohort=cohort,
        group_number=group_number,
        lead_user_id=lead.id,
        supervisor_user_id=supervisor.id if supervisor else None,
        join_code=join_code or TeamService.generate_unique_join_code(db, workspace.id),
        join_code_enabled=True,
        status=TeamStatus.ACTIVE if supervisor else TeamStatus.AWAITING_SUPERVISOR,
    )
    db.add(team)
    db.flush()
    db.add(
        TeamMember(
            team_id=team.id,
            workspace_id=workspace.id,
            user_id=lead.id,
            invited_email=lead.email,
            role_in_team=TeamMemberRole.LEAD,
            invite_status=TeamInviteStatus.ACCEPTED,
        )
    )
    for member in extra_members or []:
        db.add(
            TeamMember(
                team_id=team.id,
                workspace_id=workspace.id,
                user_id=member.id,
                invited_email=member.email,
                role_in_team=TeamMemberRole.MEMBER,
                invite_status=TeamInviteStatus.ACCEPTED,
            )
        )
    db.commit()
    return team
