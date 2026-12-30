"""Idempotent workspace & staff bootstrap script for ProjectSynapse.

By default (no flags), populates ONLY core workspace and active staff accounts:
- Default workspace (`default-university`: Computer Science · FYP Workspace)
- Tenant Admin: Ma'am Zobia Zafar (`zobia.zafar@usa.edu.pk`)
- Convener-enabled Faculty Evaluator: Touseef Javaid (`touseef.javaid@usa.edu.pk`, is_convener=True)
- Supervisor: Ma'am Asima Afzal (`asima.afzal@usa.edu.pk`)

Pass `--with-dummies` explicitly to also seed demo/dummy fixtures:
- Dummy staff: Dr. Hira Nadeem (`hira.nadeem@example.edu`), Dr. Sana Mir (`sana.mir@example.edu`)
- Dummy students & teams: Project Synapse (`SYNA-2026`), ClinicAtlas (`CLIN-2026`),
  AccessPath (`ACCE-2026`), and unassigned student Ayesha Noor (`ayesha.noor@example.edu`)
- Archive demo proposals: `FYP-2024-089`, `FYP-2024-071`, `FYP-2025-033`,
  `FYP-2024-052`, and `FYP-2026-014` with pgvector embeddings and sample similarity run.

Run from `backend/`:
    .\.venv\Scripts\python.exe scripts\seed_demo.py
    .\.venv\Scripts\python.exe scripts\seed_demo.py --with-dummies
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

# Ensure `backend/` is on sys.path when invoked as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models.auth import User, Workspace, WorkspaceMembership, WorkspaceRole
from app.models.proposal import Proposal, ProposalDNARecord
from app.models.similarity import SimilarityMatch, SimilarityRun
from app.models.team import (
    Team,
    TeamInviteStatus,
    TeamMember,
    TeamMemberRole,
    TeamStatus,
)
from app.schemas.proposal import ProposalStatus
from app.schemas.proposal_dna import AuthorInfo, ExtractionMetadata, ProposalDNA
from app.services.embedding_service import EmbeddingService
from app.services.similarity_service import SimilarityService
from app.services.workspace_service import WorkspaceService

DEMO_PASSWORD = "SynapseDemo!2026"


def _upsert_user(
    db: Session,
    *,
    email: str,
    full_name: str,
    must_change_password: bool = False,
) -> User:
    normalized = email.lower()
    user = db.execute(select(User).where(User.email == normalized)).scalar_one_or_none()
    if user is None:
        user = User(
            email=normalized,
            full_name=full_name,
            registration_id=None,
            password_hash=hash_password(DEMO_PASSWORD),
            is_active=True,
            must_change_password=must_change_password,
        )
        db.add(user)
        db.flush()
    return user


def _upsert_membership(
    db: Session,
    *,
    user: User,
    workspace: Workspace,
    role: WorkspaceRole,
    is_convener: bool = False,
    registration_id: str | None = None,
    invite_status: str = "accepted",
    credentials_status: str = "active",
) -> WorkspaceMembership:
    mem = db.execute(
        select(WorkspaceMembership).where(
            WorkspaceMembership.user_id == user.id,
            WorkspaceMembership.workspace_id == workspace.id,
        )
    ).scalar_one_or_none()
    if mem is None:
        mem = WorkspaceMembership(
            user_id=user.id,
            workspace_id=workspace.id,
            role=role,
            is_convener=is_convener,
            registration_id=registration_id,
            invite_status=invite_status,
            credentials_status=credentials_status,
        )
        db.add(mem)
        db.flush()
    return mem


def _upsert_team(
    db: Session,
    *,
    workspace: Workspace,
    team_name: str,
    cohort: str,
    lead: User,
    members: list[User],
    supervisor: User | None,
    status: TeamStatus,
    join_code: str,
) -> Team:
    team = db.execute(
        select(Team).where(
            Team.workspace_id == workspace.id, Team.team_name == team_name
        )
    ).scalar_one_or_none()
    if team is None:
        from app.services.team_service import TeamService

        group_number = TeamService._allocate_next_group_number(db, workspace.id, cohort)
        team = Team(
            workspace_id=workspace.id,
            team_name=team_name,
            cohort=cohort,
            group_number=group_number,
            lead_user_id=lead.id,
            supervisor_user_id=supervisor.id if supervisor else None,
            join_code=join_code,
            join_code_enabled=True,
            status=status,
        )
        db.add(team)
        db.flush()

        for member_user in members:
            db.add(
                TeamMember(
                    team_id=team.id,
                    workspace_id=workspace.id,
                    user_id=member_user.id,
                    invited_email=member_user.email,
                    role_in_team=(
                        TeamMemberRole.LEAD
                        if member_user.id == lead.id
                        else TeamMemberRole.MEMBER
                    ),
                    invite_status=TeamInviteStatus.ACCEPTED,
                )
            )
        db.flush()
    elif team.join_code != join_code:
        team.join_code = join_code
        db.add(team)
        db.flush()
    return team


def seed_demo(db: Session, *, with_dummies: bool = False) -> None:
    settings = get_settings()
    ws = WorkspaceService.ensure_default_workspace(db, settings)

    # Core Staff & Admin accounts (always ensured)
    admin = _upsert_user(
        db, email="zobia.zafar@usa.edu.pk", full_name="Ma'am Zobia Zafar"
    )
    _upsert_membership(db, user=admin, workspace=ws, role=WorkspaceRole.TENANT_ADMIN)

    evaluator = _upsert_user(
        db, email="touseef.javaid@usa.edu.pk", full_name="Touseef Javaid"
    )
    _upsert_membership(
        db,
        user=evaluator,
        workspace=ws,
        role=WorkspaceRole.FACULTY_EVALUATOR,
        is_convener=True,
        credentials_status="replaced",
    )

    sup_asima = _upsert_user(
        db, email="asima.afzal@usa.edu.pk", full_name="Ma'am Asima Afzal"
    )
    _upsert_membership(
        db,
        user=sup_asima,
        workspace=ws,
        role=WorkspaceRole.SUPERVISOR,
        credentials_status="replaced",
    )

    if with_dummies:
        readonly_eval = _upsert_user(
            db, email="hira.nadeem@example.edu", full_name="Dr. Hira Nadeem"
        )
        _upsert_membership(
            db,
            user=readonly_eval,
            workspace=ws,
            role=WorkspaceRole.FACULTY_EVALUATOR,
            is_convener=False,
            credentials_status="replaced",
        )

        sup_sana = _upsert_user(
            db, email="sana.mir@example.edu", full_name="Dr. Sana Mir"
        )
        _upsert_membership(
            db,
            user=sup_sana,
            workspace=ws,
            role=WorkspaceRole.SUPERVISOR,
            credentials_status="replaced",
        )

        # Team 1: Active Team (Project Synapse — 3 dummy students, supervisor assigned)
        talha = _upsert_user(db, email="talha@example.edu", full_name="Muhammad Talha")
        ahmad = _upsert_user(db, email="ahmad@example.edu", full_name="Ahmad Yaqoob")
        yousaf = _upsert_user(db, email="yousaf@example.edu", full_name="Muhammad Yousaf")
        _upsert_membership(
            db,
            user=talha,
            workspace=ws,
            role=WorkspaceRole.STUDENT_SUBMITTER,
            registration_id="FYPCS-F26-RG278",
        )
        _upsert_membership(
            db,
            user=ahmad,
            workspace=ws,
            role=WorkspaceRole.STUDENT_SUBMITTER,
            registration_id="FYPCS-F26-RG279",
        )
        _upsert_membership(
            db,
            user=yousaf,
            workspace=ws,
            role=WorkspaceRole.STUDENT_SUBMITTER,
            registration_id=None,  # Pending Registration ID for live Convener edit demo
        )
        synapse_team = _upsert_team(
            db,
            workspace=ws,
            team_name="Project Synapse",
            cohort="Fall 2026",
            lead=talha,
            members=[talha, ahmad, yousaf],
            supervisor=sup_asima,
            status=TeamStatus.ACTIVE,
            join_code="SYNA-2026",
        )

        # Team 2: Awaiting Supervisor (ClinicAtlas — 2 dummy students, no supervisor yet)
        sara = _upsert_user(db, email="sara@example.edu", full_name="Sara Malik")
        bilal = _upsert_user(db, email="bilal@example.edu", full_name="Bilal Ahmed")
        _upsert_membership(
            db,
            user=sara,
            workspace=ws,
            role=WorkspaceRole.STUDENT_SUBMITTER,
            registration_id="FYPCS-F26-RG301",
        )
        _upsert_membership(
            db,
            user=bilal,
            workspace=ws,
            role=WorkspaceRole.STUDENT_SUBMITTER,
            registration_id=None,
        )
        _upsert_team(
            db,
            workspace=ws,
            team_name="ClinicAtlas",
            cohort="Fall 2026",
            lead=sara,
            members=[sara, bilal],
            supervisor=None,
            status=TeamStatus.AWAITING_SUPERVISOR,
            join_code="CLIN-2026",
        )

        # Team 3: Forming (AccessPath — 1 dummy student, no supervisor yet)
        hamza = _upsert_user(db, email="hamza@example.edu", full_name="Hamza Raza")
        _upsert_membership(
            db,
            user=hamza,
            workspace=ws,
            role=WorkspaceRole.STUDENT_SUBMITTER,
            registration_id=None,
        )
        _upsert_team(
            db,
            workspace=ws,
            team_name="AccessPath",
            cohort="Fall 2026",
            lead=hamza,
            members=[hamza],
            supervisor=None,
            status=TeamStatus.FORMING,
            join_code="ACCE-2026",
        )

        # Unassigned dummy student
        ayesha = _upsert_user(db, email="ayesha.noor@example.edu", full_name="Ayesha Noor")
        _upsert_membership(
            db,
            user=ayesha,
            workspace=ws,
            role=WorkspaceRole.STUDENT_SUBMITTER,
            registration_id=None,
        )

        _seed_archive_and_similarity(
            db,
            ws=ws,
            settings=settings,
            synapse_team=synapse_team,
            talha=talha,
            admin=admin,
            evaluator=evaluator,
        )

    db.commit()
    mode_label = "with dummy fixtures" if with_dummies else "core workspace & staff only"
    print(f"Seeded workspace '{ws.slug}' ({ws.name}) successfully ({mode_label}).")
    print(f"Default bootstrap password (new accounts only): {DEMO_PASSWORD}")
    print("  Admin:              zobia.zafar@usa.edu.pk")
    print("  Evaluator/Convener: touseef.javaid@usa.edu.pk (is_convener=True)")
    print("  Supervisor:         asima.afzal@usa.edu.pk")
    if with_dummies:
        print("  Dummy Evaluator:    hira.nadeem@example.edu")
        print("  Dummy Supervisor:   sana.mir@example.edu")
        print(
            "  Dummy Students:     talha@example.edu (SYNA-2026), sara@example.edu "
            "(CLIN-2026), hamza@example.edu (ACCE-2026), ayesha.noor@example.edu (Unassigned)"
        )
        print(
            "  Dummy Archive:      FYP-2026-014 (Project Synapse) + 4 historical archive "
            "proposals with pgvector embeddings"
        )
    else:
        print(
            "  (Dummy staff, students, teams, and archive proposals skipped; "
            "pass --with-dummies to include.)"
        )


def _upsert_seeded_proposal(
    db: Session,
    *,
    ws: Workspace,
    uploaded_by: str,
    team_id: str | None,
    filename: str,
    dna: ProposalDNA,
    settings: Settings,
) -> Proposal:
    sha = hashlib.sha256(f"{ws.slug}:{filename}".encode()).hexdigest()
    proposal = db.execute(
        select(Proposal).where(
            Proposal.tenant_id == ws.slug, Proposal.sha256_hash == sha
        )
    ).scalar_one_or_none()

    if proposal is None:
        proposal = Proposal(
            tenant_id=ws.slug,
            uploaded_by=uploaded_by,
            team_id=team_id,
            original_filename=filename,
            content_type="application/pdf",
            file_size_bytes=245_760,
            sha256_hash=sha,
            storage_key=f"tenants/{ws.slug}/proposals/seeded/{filename}",
            status=ProposalStatus.DNA_EXTRACTED,
            page_count=14,
        )
        db.add(proposal)
        db.flush()

        db.add(
            ProposalDNARecord(
                proposal_id=proposal.id,
                tenant_id=ws.slug,
                title=dna.title[:512],
                domain=dna.domain[:128],
                dna_payload=dna.model_dump(mode="json"),
                extractor_provider="seed",
                extractor_model="seed-demo-v1",
                schema_version="1.0",
            )
        )
        db.flush()
    elif team_id is not None and proposal.team_id != team_id:
        proposal.team_id = team_id
        db.add(proposal)
        db.flush()

    EmbeddingService.embed_proposal(
        db,
        workspace_id=ws.id,
        proposal_id=proposal.id,
        dna=dna,
        settings=settings,
    )
    return proposal


def _seed_archive_and_similarity(
    db: Session,
    *,
    ws: Workspace,
    settings: Settings,
    synapse_team: Team,
    talha: User,
    admin: User,
    evaluator: User,
) -> None:
    meta = ExtractionMetadata(
        extractor_provider="seed",
        extractor_model="seed-demo-v1",
        schema_version="1.0",
    )

    archive_specs: list[tuple[str, str | None, str, ProposalDNA]] = [
        (
            "FYP-2024-089_Smart_Thesis_Repository.pdf",
            None,
            admin.id,
            ProposalDNA(
                title="Smart Thesis Repository",
                authors=[AuthorInfo(name="Usman Tariq", identifier="FYPCS-F24-RG112")],
                supervisor="Dr. Sana Mir",
                domain="Natural Language Processing",
                problem_statement=(
                    "Past theses are stored across disconnected archives, so students and "
                    "evaluators struggle to find relevant work. Keyword matching misses "
                    "conceptual overlap between final year proposals."
                ),
                proposed_solution=(
                    "Index thesis abstracts and keywords in PostgreSQL, then use semantic "
                    "retrieval embeddings to recommend related theses to students during "
                    "proposal review."
                ),
                research_questions=["How can semantic retrieval improve thesis discovery?"],
                objectives=["Build searchable thesis archive with vector embeddings."],
                key_features=["PDF archive indexing", "Semantic retrieval search"],
                tech_stack=["Python", "FastAPI", "PostgreSQL", "pgvector", "React"],
                datasets_or_inputs=["Department FYP thesis PDFs"],
                architecture_summary=(
                    "FastAPI backend with PostgreSQL pgvector embeddings and React web client "
                    "for archive search and semantic retrieval."
                ),
                extraction_metadata=meta,
            ),
        ),
        (
            "FYP-2024-071_Automated_FYP_Portal.pdf",
            None,
            admin.id,
            ProposalDNA(
                title="Automated FYP Portal",
                authors=[AuthorInfo(name="Ayesha Kamran", identifier="FYPCS-F24-RG091")],
                supervisor="Ma'am Asima Afzal",
                domain="Academic Workflow Systems",
                problem_statement=(
                    "FYP proposals are reviewed across disconnected archives and spreadsheets, "
                    "causing delays in supervisor allocation, team registration, and duplicate "
                    "proposal screening."
                ),
                proposed_solution=(
                    "Provide a multi-tenant web portal for student team formation, supervisor "
                    "assignment, proposal PDF submission, and automated duplicate screening "
                    "for faculty evaluators."
                ),
                research_questions=["How can automated intake reduce FYP review bottlenecks?"],
                objectives=["Centralize FYP submissions, RBAC governance, and overlap checks."],
                key_features=["Role-based FYP portal", "PDF submission workflow", "Overlap alerts"],
                tech_stack=["Python", "FastAPI", "PostgreSQL", "React", "Tailwind CSS"],
                datasets_or_inputs=["University FYP proposals and team rosters"],
                architecture_summary=(
                    "Multi-tenant FastAPI microservice gateway with PostgreSQL persistence, "
                    "object storage for proposal PDFs, and React enterprise dashboard."
                ),
                extraction_metadata=meta,
            ),
        ),
        (
            "FYP-2025-033_Research_Topic_Recommender.pdf",
            None,
            admin.id,
            ProposalDNA(
                title="Research Topic Recommender",
                authors=[AuthorInfo(name="Zainab Fatima", identifier="FYPCS-F25-RG044")],
                supervisor="Dr. Sana Mir",
                domain="Natural Language Processing",
                problem_statement=(
                    "Students struggle to identify novel capstone topics because keyword "
                    "search across disconnected archives fails to highlight conceptual overlap."
                ),
                proposed_solution=(
                    "Extract structured metadata from past proposals and apply dense semantic "
                    "retrieval with cosine similarity ranking to recommend distinct research "
                    "directions."
                ),
                research_questions=[
                    "Does section-level semantic scoring outperform keyword search?"
                ],
                objectives=["Rank candidate topics using dense vector similarity."],
                key_features=["Section-level embeddings", "Cosine similarity ranking"],
                tech_stack=["Python", "PostgreSQL", "pgvector", "scikit-learn"],
                datasets_or_inputs=["Historical CS capstone abstracts"],
                architecture_summary=(
                    "Python NLP pipeline extracting structured proposal metadata and indexing "
                    "dense vectors in PostgreSQL for top-K cosine similarity retrieval."
                ),
                extraction_metadata=meta,
            ),
        ),
        (
            "FYP-2024-052_Capstone_Tracker.pdf",
            None,
            admin.id,
            ProposalDNA(
                title="Capstone Tracker",
                authors=[AuthorInfo(name="Bilal Tariq", identifier="FYPCS-F24-RG188")],
                supervisor="Ma'am Asima Afzal",
                domain="Project Management",
                problem_statement=(
                    "Supervisors lack visibility into weekly milestone progress, Gantt chart "
                    "deadlines, and sprint attendance across student capstone groups."
                ),
                proposed_solution=(
                    "Deliver a lightweight milestone calendar and supervisor check-in tracker "
                    "with automated email reminders and rubric scorecards."
                ),
                research_questions=[
                    "Do structured weekly check-ins improve capstone completion rates?"
                ],
                objectives=["Track weekly capstone milestones and supervisor sign-offs."],
                key_features=["Milestone calendar", "Attendance logs", "Rubric export"],
                tech_stack=["Node.js", "Express", "MongoDB", "Vue.js"],
                datasets_or_inputs=["Weekly milestone logs"],
                architecture_summary=(
                    "Express REST API backed by MongoDB with a Vue.js calendar dashboard."
                ),
                extraction_metadata=meta,
            ),
        ),
    ]

    archive_map: dict[str, Proposal] = {}
    for fname, t_id, owner_id, dna in archive_specs:
        archive_map[dna.title] = _upsert_seeded_proposal(
            db,
            ws=ws,
            uploaded_by=owner_id,
            team_id=t_id,
            filename=fname,
            dna=dna,
            settings=settings,
        )

    synapse_dna = ProposalDNA(
        title="Project Synapse",
        authors=[
            AuthorInfo(name="Muhammad Talha", identifier="FYPCS-F26-RG278"),
            AuthorInfo(name="Ahmad Yaqoob", identifier="FYPCS-F26-RG279"),
            AuthorInfo(name="Muhammad Yousaf", identifier=None),
        ],
        supervisor="Ma'am Asima Afzal",
        domain="Natural Language Processing",
        problem_statement=(
            "FYP proposals are reviewed across disconnected archives. Keyword matching "
            "misses conceptual overlap, allowing duplicate proposals while making it hard "
            "to distinguish valid evolved lineage from redundant submissions."
        ),
        proposed_solution=(
            "Turn each submission into a structured Proposal DNA record and combine "
            "semantic retrieval via PostgreSQL pgvector HNSW with multi-factor novelty "
            "scoring, RBAC governance, and calibrated evaluator decisions."
        ),
        research_questions=[
            "How accurately does section-level Proposal DNA + pgvector HNSW "
            "detect conceptual overlap?"
        ],
        objectives=[
            "Extract validated Proposal DNA from PDF/DOCX documents.",
            "Compute calibrated multi-factor similarity against tenant FYP archives.",
        ],
        key_features=[
            "Structured Proposal DNA extraction",
            "pgvector HNSW semantic retrieval",
            "Multi-factor novelty calibration",
            "Team-scoped RBAC and Convener governance",
        ],
        tech_stack=["Python", "FastAPI", "PostgreSQL", "pgvector", "React", "Tailwind CSS"],
        datasets_or_inputs=["University FYP proposal PDFs and DOCX archives"],
        architecture_summary=(
            "Multi-tenant FastAPI gateway with PyMuPDF ingestion, PostgreSQL pgvector HNSW "
            "section embeddings, MinIO object storage, and React enterprise portal."
        ),
        extraction_metadata=meta,
    )
    synapse_prop = _upsert_seeded_proposal(
        db,
        ws=ws,
        uploaded_by=talha.id,
        team_id=synapse_team.id,
        filename="FYP-2026-014_Project_Synapse.pdf",
        dna=synapse_dna,
        settings=settings,
    )

    # Ensure Project Synapse has a similarity run (idempotent: only run if none exists yet)
    existing_run = db.execute(
        select(SimilarityRun)
        .where(
            SimilarityRun.workspace_id == ws.id,
            SimilarityRun.source_proposal_id == synapse_prop.id,
        )
        .limit(1)
    ).scalar_one_or_none()
    if existing_run is None:
        existing_run = SimilarityService.run_similarity_for_proposal(
            db,
            workspace=ws,
            proposal=synapse_prop,
            settings=settings,
            ensure_embeddings=False,
        )

    # Seed one sample evaluator verdict idempotently (no duplicate AuditEvents on re-run)
    smart_thesis = archive_map.get("Smart Thesis Repository")
    if smart_thesis is not None:
        match = db.execute(
            select(SimilarityMatch).where(
                SimilarityMatch.run_id == existing_run.id,
                SimilarityMatch.target_proposal_id == smart_thesis.id,
            )
        ).scalar_one_or_none()
        if match is not None and match.decided_by_user_id is None:
            SimilarityService.update_match_verdict(
                db,
                workspace=ws,
                match_id=match.id,
                actor=evaluator,
                assessment="evolved_lineage",
                verdict_note=(
                    "Adds section-level Proposal DNA extraction and calibrated multi-factor "
                    "scoring beyond the 2024 Smart Thesis Repository."
                ),
            )


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Bootstrap ProjectSynapse workspace and core staff accounts."
    )
    parser.add_argument(
        "--with-dummies",
        action="store_true",
        default=False,
        help=(
            "Also seed dummy staff (hira.nadeem@example.edu, sana.mir@example.edu), "
            "dummy students/teams, and archive demo proposals."
        ),
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    with SessionLocal() as session:
        seed_demo(session, with_dummies=args.with_dummies)
