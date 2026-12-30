from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditEvent
from app.models.auth import User, Workspace, WorkspaceRole
from app.models.proposal import Proposal, ProposalDNARecord
from app.models.similarity import ProposalEmbedding, SimilarityMatch
from app.schemas.proposal import ProposalStatus
from app.schemas.proposal_dna import AuthorInfo, ExtractionMetadata, ProposalDNA
from app.services.embedding_service import (
    DeterministicLocalEmbedder,
    EmbeddingService,
    cosine_similarity,
)
from tests.conftest import TEST_SETTINGS, create_active_team, create_authenticated_headers


def _seed_dna_proposal(
    db: Session,
    *,
    workspace: Workspace,
    owner: User,
    team_id: str | None,
    filename: str,
    title: str,
    domain: str,
    problem: str,
    solution: str,
    architecture: str,
    tech_stack: list[str],
    embed: bool = True,
) -> Proposal:
    dna = ProposalDNA(
        title=title,
        authors=[AuthorInfo(name=owner.full_name)],
        supervisor="Ma'am Asima Afzal",
        domain=domain,
        problem_statement=problem,
        proposed_solution=solution,
        research_questions=["How effective is semantic retrieval?"],
        objectives=["Build validated novelty analysis."],
        key_features=["Proposal DNA", "pgvector HNSW"],
        tech_stack=tech_stack,
        datasets_or_inputs=["FYP proposals"],
        architecture_summary=architecture,
        extraction_metadata=ExtractionMetadata(
            extractor_provider="mock",
            extractor_model="test-mock",
            schema_version="1.0",
        ),
    )
    prop = Proposal(
        tenant_id=workspace.slug,
        uploaded_by=owner.id,
        team_id=team_id,
        original_filename=filename,
        content_type="application/pdf",
        file_size_bytes=2048,
        sha256_hash=hashlib.sha256(f"{workspace.slug}:{filename}:{title}".encode()).hexdigest(),
        storage_key=f"tenants/{workspace.slug}/proposals/test/{filename}",
        status=ProposalStatus.DNA_EXTRACTED,
        page_count=10,
    )
    db.add(prop)
    db.flush()
    db.add(
        ProposalDNARecord(
            proposal_id=prop.id,
            tenant_id=workspace.slug,
            title=title,
            domain=domain,
            dna_payload=dna.model_dump(mode="json"),
            extractor_provider="mock",
            extractor_model="test-mock",
            schema_version="1.0",
        )
    )
    db.flush()
    if embed:
        EmbeddingService.embed_proposal(
            db,
            workspace_id=workspace.id,
            proposal_id=prop.id,
            dna=dna,
            settings=TEST_SETTINGS,
        )
    db.commit()
    return prop


def test_deterministic_embeddings_upsert_and_cosine_ordering(db_session: Session) -> None:
    embedder = DeterministicLocalEmbedder()
    v_synapse = embedder.embed_texts(
        ["semantic retrieval pgvector proposal dna disconnected archives"]
    )[0]
    v_close = embedder.embed_texts(
        ["semantic retrieval pgvector thesis archive disconnected archives"]
    )[0]
    v_far = embedder.embed_texts(
        ["solar panel inverter voltage telemetry raspberry pi agriculture"]
    )[0]

    assert len(v_synapse) == 384
    assert cosine_similarity(v_synapse, v_synapse) > 0.999
    assert cosine_similarity(v_synapse, v_close) > cosine_similarity(v_synapse, v_far)

    _, admin, ws = create_authenticated_headers(
        db_session,
        email="emb-admin@example.edu",
        full_name="Emb Admin",
        workspace_slug="emb-ws",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    prop = _seed_dna_proposal(
        db_session,
        workspace=ws,
        owner=admin,
        team_id=None,
        filename="FYP-2026-001.pdf",
        title="Synapse Test",
        domain="NLP",
        problem="Disconnected archives miss conceptual overlap.",
        solution="Use semantic retrieval and pgvector.",
        architecture="FastAPI + PostgreSQL pgvector",
        tech_stack=["Python", "FastAPI", "pgvector"],
        embed=True,
    )
    dna = ProposalDNA.model_validate(
        db_session.execute(
            select(ProposalDNARecord).where(ProposalDNARecord.proposal_id == prop.id)
        )
        .scalar_one()
        .dna_payload
    )
    # Re-embed same proposal and ensure exact 5 section rows (zero orphans)
    EmbeddingService.embed_proposal(
        db_session,
        workspace_id=ws.id,
        proposal_id=prop.id,
        dna=dna,
        settings=TEST_SETTINGS,
    )
    db_session.commit()
    rows = (
        db_session.execute(
            select(ProposalEmbedding).where(ProposalEmbedding.proposal_id == prop.id)
        )
        .scalars()
        .all()
    )
    assert len(rows) == 5


def test_similarity_scoping_verdicts_and_calibration_lifecycle(
    client, db_session: Session
) -> None:
    h_admin, admin, ws = create_authenticated_headers(
        db_session,
        email="sim-admin@example.edu",
        full_name="Sim Admin",
        workspace_slug="sim-ws",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    h_eval, evaluator, _ = create_authenticated_headers(
        db_session,
        email="sim-eval@example.edu",
        full_name="Sim Evaluator",
        workspace_slug="sim-ws",
        role=WorkspaceRole.FACULTY_EVALUATOR,
    )
    h_sup_assigned, sup_assigned, _ = create_authenticated_headers(
        db_session,
        email="sim-sup1@example.edu",
        full_name="Assigned Supervisor",
        workspace_slug="sim-ws",
        role=WorkspaceRole.SUPERVISOR,
    )
    h_sup_other, sup_other, _ = create_authenticated_headers(
        db_session,
        email="sim-sup2@example.edu",
        full_name="Other Supervisor",
        workspace_slug="sim-ws",
        role=WorkspaceRole.SUPERVISOR,
    )
    h_stu_a, stu_a, _ = create_authenticated_headers(
        db_session,
        email="sim-stu-a@example.edu",
        full_name="Student Alpha",
        workspace_slug="sim-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    h_stu_b, stu_b, _ = create_authenticated_headers(
        db_session,
        email="sim-stu-b@example.edu",
        full_name="Student Beta",
        workspace_slug="sim-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )

    team_a = create_active_team(
        db_session,
        workspace=ws,
        team_name="Team Alpha",
        lead=stu_a,
        supervisor=sup_assigned,
    )
    create_active_team(
        db_session,
        workspace=ws,
        team_name="Team Beta",
        lead=stu_b,
        supervisor=sup_other,
    )

    # Seed historical archive proposal + Team Alpha proposal with overlapping concepts
    _seed_dna_proposal(
        db_session,
        workspace=ws,
        owner=admin,
        team_id=None,
        filename="FYP-2024-089_Smart_Thesis_Repository.pdf",
        title="Smart Thesis Repository",
        domain="NLP",
        problem=(
            "Past theses are stored across disconnected archives so keyword matching "
            "misses conceptual overlap between proposals."
        ),
        solution=(
            "Use semantic retrieval with PostgreSQL pgvector embeddings to recommend "
            "related theses during proposal review."
        ),
        architecture="FastAPI backend with PostgreSQL pgvector and React frontend.",
        tech_stack=["Python", "FastAPI", "PostgreSQL", "pgvector", "React"],
    )
    prop_a = _seed_dna_proposal(
        db_session,
        workspace=ws,
        owner=stu_a,
        team_id=team_a.id,
        filename="FYP-2026-014_Project_Synapse.pdf",
        title="Project Synapse",
        domain="NLP",
        problem=(
            "FYP proposals are reviewed across disconnected archives where keyword "
            "matching misses conceptual overlap."
        ),
        solution=(
            "Extract Proposal DNA and combine semantic retrieval with PostgreSQL "
            "pgvector HNSW scoring during proposal review."
        ),
        architecture="FastAPI microservice gateway with PostgreSQL pgvector and React.",
        tech_stack=["Python", "FastAPI", "PostgreSQL", "pgvector", "React"],
    )

    # Second workspace for cross-tenant isolation test
    h_other_tenant, _, _ = create_authenticated_headers(
        db_session,
        email="other-sim-admin@example.edu",
        full_name="Other Tenant Admin",
        workspace_slug="other-sim-ws",
        role=WorkspaceRole.TENANT_ADMIN,
    )

    # 1. Pending state when auto_compute=false before any run
    pending_resp = client.get(
        f"/api/v1/similarity/proposals/{prop_a.id}?auto_compute=false",
        headers=h_stu_a,
    )
    assert pending_resp.status_code == 200
    assert pending_resp.json()["status"] == "pending"

    # 2. Student A (own team) triggers auto-compute and gets matches
    rep_resp = client.get(
        f"/api/v1/similarity/proposals/{prop_a.id}",
        headers=h_stu_a,
    )
    assert rep_resp.status_code == 200
    rep = rep_resp.json()
    assert rep["status"] == "completed"
    assert rep["calibration_version"] == 1
    assert len(rep["matches"]) >= 1
    top_match = rep["matches"][0]
    assert top_match["target_title"] == "Smart Thesis Repository"
    assert top_match["graph_lineage_score"] == 0.0
    # Verify default 40/30/30 composite formula
    expected_comp = round(
        0.40 * top_match["semantic_score"]
        + 0.30 * top_match["problem_score"]
        + 0.30 * top_match["architecture_score"],
        4,
    )
    assert abs(top_match["composite_score"] - expected_comp) <= 0.001
    assert len(top_match["snippets"]["shared_phrases"]) >= 1

    # 3. Role & team scoping checks
    assert (
        client.get(f"/api/v1/similarity/proposals/{prop_a.id}", headers=h_stu_b).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/similarity/proposals/{prop_a.id}", headers=h_sup_assigned
        ).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/similarity/proposals/{prop_a.id}", headers=h_sup_other
        ).status_code
        == 404
    )
    assert (
        client.get(f"/api/v1/similarity/proposals/{prop_a.id}", headers=h_eval).status_code
        == 200
    )
    assert (
        client.get(
            f"/api/v1/similarity/proposals/{prop_a.id}", headers=h_other_tenant
        ).status_code
        == 404
    )

    # 4. Verdict RBAC: student & supervisor get 403; evaluator gets 200 + AuditEvent
    match_id = top_match["id"]
    assert (
        client.patch(
            f"/api/v1/similarity/matches/{match_id}/verdict",
            headers=h_stu_a,
            json={"assessment": "evolved_lineage"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/similarity/matches/{match_id}/verdict",
            headers=h_sup_assigned,
            json={"assessment": "evolved_lineage"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/similarity/matches/{match_id}/verdict",
            headers=h_other_tenant,
            json={"assessment": "evolved_lineage"},
        ).status_code
        == 404
    )

    verdict_resp = client.patch(
        f"/api/v1/similarity/matches/{match_id}/verdict",
        headers=h_eval,
        json={
            "assessment": "evolved_lineage",
            "verdict_note": "Valid evolution adding Proposal DNA.",
        },
    )
    assert verdict_resp.status_code == 200
    assert verdict_resp.json()["assessment"] == "evolved_lineage"
    assert verdict_resp.json()["decided_by_user_id"] == evaluator.id

    verdict_events = (
        db_session.execute(
            select(AuditEvent).where(
                AuditEvent.workspace_id == ws.id,
                AuditEvent.action == "similarity.verdict_updated",
            )
        )
        .scalars()
        .all()
    )
    assert len(verdict_events) == 1

    # 5. Calibration validation & apply/replay
    # Sum != 100% -> 422
    assert (
        client.patch(
            "/api/v1/workspaces/current/calibration/draft",
            headers=h_eval,
            json={
                "semantic": 0.50,
                "problem": 0.30,
                "architecture": 0.10,
                "tech_stack": 0.0,
                "graph_lineage": 0.0,
            },
        ).status_code
        == 422
    )
    # graph_lineage > 0 -> 422
    assert (
        client.patch(
            "/api/v1/workspaces/current/calibration/draft",
            headers=h_eval,
            json={
                "semantic": 0.30,
                "problem": 0.30,
                "architecture": 0.30,
                "tech_stack": 0.0,
                "graph_lineage": 0.10,
            },
        ).status_code
        == 422
    )
    # Student cannot edit calibration -> 403
    assert (
        client.patch(
            "/api/v1/workspaces/current/calibration/draft",
            headers=h_stu_a,
            json={
                "semantic": 0.35,
                "problem": 0.25,
                "architecture": 0.25,
                "tech_stack": 0.15,
                "graph_lineage": 0.0,
            },
        ).status_code
        == 403
    )

    # Valid draft -> sets replay_pending = True
    draft_resp = client.patch(
        "/api/v1/workspaces/current/calibration/draft",
        headers=h_admin,
        json={
            "semantic": 0.35,
            "problem": 0.25,
            "architecture": 0.25,
            "tech_stack": 0.15,
            "graph_lineage": 0.0,
        },
    )
    assert draft_resp.status_code == 200
    assert draft_resp.json()["replay_pending"] is True

    # Apply calibration -> replays proposals, clears replay_pending, preserves manual verdict
    apply_resp = client.post(
        "/api/v1/workspaces/current/calibration/apply",
        headers=h_admin,
    )
    assert apply_resp.status_code == 200
    applied = apply_resp.json()
    assert applied["config"]["replay_pending"] is False
    assert applied["config"]["version"] == 2
    assert applied["replayed_proposals"] >= 2

    replayed_rep = client.get(
        f"/api/v1/similarity/proposals/{prop_a.id}", headers=h_eval
    ).json()
    assert replayed_rep["calibration_version"] == 2
    assert replayed_rep["matches"][0]["assessment"] == "evolved_lineage"
    assert (
        replayed_rep["matches"][0]["verdict_note"]
        == "Valid evolution adding Proposal DNA."
    )

    # Verify AuditEvents recorded for draft + apply
    cal_actions = {
        ev.action
        for ev in db_session.execute(
            select(AuditEvent).where(AuditEvent.workspace_id == ws.id)
        )
        .scalars()
        .all()
    }
    assert "calibration.draft_updated" in cal_actions
    assert "calibration.applied" in cal_actions
    assert (
        db_session.execute(
            select(SimilarityMatch).where(
                SimilarityMatch.workspace_id == ws.id,
                SimilarityMatch.calibration_version == 2,
            )
        )
        .scalars()
        .first()
        is not None
    )


def test_teammate_and_assigned_supervisor_share_identical_proposal_and_report_parity(
    client, db_session: Session
) -> None:
    h_admin, admin, ws = create_authenticated_headers(
        db_session,
        email="par-admin@example.edu",
        full_name="Ma'am Zobia Zafar",
        workspace_slug="parity-ws",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    h_eval, _, _ = create_authenticated_headers(
        db_session,
        email="par-eval@example.edu",
        full_name="Touseef Javaid",
        workspace_slug="parity-ws",
        role=WorkspaceRole.FACULTY_EVALUATOR,
    )
    h_sup_assigned, sup_assigned, _ = create_authenticated_headers(
        db_session,
        email="par-sup1@example.edu",
        full_name="Ma'am Asima Afzal",
        workspace_slug="parity-ws",
        role=WorkspaceRole.SUPERVISOR,
    )
    h_sup_unassigned, sup_unassigned, _ = create_authenticated_headers(
        db_session,
        email="par-sup2@example.edu",
        full_name="Dr. Sana Mir",
        workspace_slug="parity-ws",
        role=WorkspaceRole.SUPERVISOR,
    )
    h_stu_a, stu_a, _ = create_authenticated_headers(
        db_session,
        email="par-stu-a@example.edu",
        full_name="Muhammad Talha",
        workspace_slug="parity-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    h_stu_b, stu_b, _ = create_authenticated_headers(
        db_session,
        email="par-stu-b@example.edu",
        full_name="Ahmad Yaqoob",
        workspace_slug="parity-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    h_stu_c, stu_c, _ = create_authenticated_headers(
        db_session,
        email="par-stu-c@example.edu",
        full_name="Sara Malik",
        workspace_slug="parity-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    h_cross_tenant, _, _ = create_authenticated_headers(
        db_session,
        email="par-other@example.edu",
        full_name="Other Tenant Admin",
        workspace_slug="other-parity-ws",
        role=WorkspaceRole.TENANT_ADMIN,
    )

    team_shared = create_active_team(
        db_session,
        workspace=ws,
        team_name="Project Synapse",
        lead=stu_a,
        extra_members=[stu_b],
        supervisor=sup_assigned,
    )
    create_active_team(
        db_session,
        workspace=ws,
        team_name="ClinicAtlas",
        lead=stu_c,
        supervisor=sup_unassigned,
    )

    _seed_dna_proposal(
        db_session,
        workspace=ws,
        owner=admin,
        team_id=None,
        filename="FYP-2024-089_Smart_Thesis_Repository.pdf",
        title="Smart Thesis Repository",
        domain="NLP",
        problem="Past theses are stored across disconnected archives.",
        solution="Use semantic retrieval with pgvector embeddings.",
        architecture="FastAPI backend with PostgreSQL pgvector.",
        tech_stack=["Python", "FastAPI", "PostgreSQL", "pgvector"],
    )
    prop = _seed_dna_proposal(
        db_session,
        workspace=ws,
        owner=stu_a,
        team_id=team_shared.id,
        filename="FYP-2026-014_Project_Synapse.pdf",
        title="Project Synapse",
        domain="NLP",
        problem="FYP proposals are reviewed across disconnected archives.",
        solution="Combine Proposal DNA with semantic retrieval and pgvector.",
        architecture="FastAPI gateway with PostgreSQL pgvector.",
        tech_stack=["Python", "FastAPI", "PostgreSQL", "pgvector"],
    )

    # Compute similarity + record an evaluator verdict
    rep_a = client.get(f"/api/v1/similarity/proposals/{prop.id}", headers=h_stu_a).json()
    match_id = rep_a["matches"][0]["id"]
    assert (
        client.patch(
            f"/api/v1/similarity/matches/{match_id}/verdict",
            headers=h_eval,
            json={"assessment": "evolved_lineage", "verdict_note": "Valid evolution."},
        ).status_code
        == 200
    )

    # 1. Teammate Student B (did NOT upload) sees identical proposal, DNA, attribution & report
    list_b = client.get("/api/v1/proposals", headers=h_stu_b).json()
    assert list_b["total"] == 1
    item_b = list_b["items"][0]
    assert item_b["id"] == prop.id
    assert item_b["uploaded_by_name"] == "Muhammad Talha"
    assert item_b["team_name"] == "Project Synapse"
    assert item_b["supervisor_name"] == "Ma'am Asima Afzal"

    detail_b = client.get(f"/api/v1/proposals/{prop.id}", headers=h_stu_b)
    assert detail_b.status_code == 200
    assert detail_b.json()["dna"]["title"] == "Project Synapse"

    rep_b = client.get(f"/api/v1/similarity/proposals/{prop.id}", headers=h_stu_b)
    assert rep_b.status_code == 200
    rep_b_data = rep_b.json()
    assert rep_b_data["uploaded_by_name"] == "Muhammad Talha"
    assert rep_b_data["team_name"] == "Project Synapse"
    assert rep_b_data["supervisor_name"] == "Ma'am Asima Afzal"
    assert rep_b_data["matches"][0]["assessment"] == "evolved_lineage"
    assert rep_b_data["matches"][0]["verdict_note"] == "Valid evolution."
    # Student B still blocked from mutating verdicts -> 403
    assert (
        client.patch(
            f"/api/v1/similarity/matches/{match_id}/verdict",
            headers=h_stu_b,
            json={"assessment": "distinct"},
        ).status_code
        == 403
    )

    # 2. Assigned Supervisor sees identical proposal, DNA & similarity report
    sup_detail = client.get(f"/api/v1/proposals/{prop.id}", headers=h_sup_assigned)
    assert sup_detail.status_code == 200
    assert sup_detail.json()["uploaded_by_name"] == "Muhammad Talha"
    sup_rep = client.get(f"/api/v1/similarity/proposals/{prop.id}", headers=h_sup_assigned)
    assert sup_rep.status_code == 200
    assert sup_rep.json()["overall_novelty_score"] == rep_b_data["overall_novelty_score"]
    assert sup_rep.json()["matches"][0]["assessment"] == "evolved_lineage"

    # 3. Unassigned Supervisor, Outside Student C, and Cross-Tenant Admin all get 404
    for blocked_headers in (h_sup_unassigned, h_stu_c, h_cross_tenant):
        assert (
            client.get(f"/api/v1/proposals/{prop.id}", headers=blocked_headers).status_code
            == 404
        )
        assert (
            client.get(
                f"/api/v1/similarity/proposals/{prop.id}", headers=blocked_headers
            ).status_code
            == 404
        )
    assert h_admin is not None


def _make_pdf_with_text(text: str) -> bytes:
    import fitz

    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), text)
    raw = doc.tobytes()
    doc.close()
    return raw


def test_incremental_auto_refresh_on_ingest_preserves_verdicts_and_tenant_isolation(
    client, db_session: Session
) -> None:
    """Proposal 2 ingest auto-refreshes Proposal 1, preserves verdicts, and isolates tenants."""
    # Workspace A: Student A (Team A), Student B (Team B), Supervisor, Evaluator
    h_stu_a, stu_a, ws_a = create_authenticated_headers(
        db_session,
        email="inc_stu_a@uni.edu",
        role=WorkspaceRole.STUDENT_SUBMITTER,
        workspace_slug="inc-ws-a",
        full_name="Student Alpha",
    )
    h_stu_b, stu_b, _ = create_authenticated_headers(
        db_session,
        email="inc_stu_b@uni.edu",
        role=WorkspaceRole.STUDENT_SUBMITTER,
        workspace_slug="inc-ws-a",
        full_name="Student Beta",
    )
    _, sup_a, _ = create_authenticated_headers(
        db_session,
        email="inc_sup@uni.edu",
        role=WorkspaceRole.SUPERVISOR,
        workspace_slug="inc-ws-a",
        full_name="Supervisor Alpha",
    )
    h_eval, evaluator, _ = create_authenticated_headers(
        db_session,
        email="inc_eval@uni.edu",
        role=WorkspaceRole.FACULTY_EVALUATOR,
        workspace_slug="inc-ws-a",
        full_name="Dr. Evaluator",
    )
    create_active_team(
        db_session, workspace=ws_a, lead=stu_a, supervisor=sup_a, team_name="Team Alpha"
    )
    create_active_team(
        db_session, workspace=ws_a, lead=stu_b, supervisor=sup_a, team_name="Team Beta"
    )

    # Workspace B (other tenant): Student C (Team C)
    h_stu_c, stu_c, ws_b = create_authenticated_headers(
        db_session,
        email="inc_stu_c@other.edu",
        role=WorkspaceRole.STUDENT_SUBMITTER,
        workspace_slug="inc-ws-b",
        full_name="Student Gamma",
    )
    _, sup_b, _ = create_authenticated_headers(
        db_session,
        email="inc_sup_b@other.edu",
        role=WorkspaceRole.SUPERVISOR,
        workspace_slug="inc-ws-b",
        full_name="Supervisor Beta",
    )
    create_active_team(
        db_session, workspace=ws_b, lead=stu_c, supervisor=sup_b, team_name="Team Gamma"
    )

    shared_text = (
        "Proposal Intelligence & Novelty Analysis Platform\n\n"
        "Abstract\n"
        "A multi-tenant academic proposal novelty analysis platform using FastAPI, "
        "PostgreSQL pgvector HNSW embeddings, and Neo4j lineage graphs.\n\n"
        "Problem Statement\n"
        "Universities struggle to detect duplicate final year project proposals "
        "across cohorts and departments.\n\n"
        "Methodology\n"
        "Extract structured Proposal DNA with Pydantic and compute multi-factor "
        "pgvector cosine similarity."
    )

    # Seed an archive proposal in Workspace A so Proposal 1 has a match we can put a verdict on
    archive = _seed_dna_proposal(
        db_session,
        workspace=ws_a,
        owner=evaluator,
        team_id=None,
        filename="FYP-2024-089.pdf",
        title="Archive Proposal Intelligence System",
        domain="EdTech",
        problem=(
            "Universities struggle to detect duplicate final year project proposals "
            "across cohorts and departments."
        ),
        solution=(
            "A multi-tenant academic proposal novelty analysis platform using FastAPI "
            "and PostgreSQL pgvector HNSW embeddings."
        ),
        architecture="FastAPI + PostgreSQL + pgvector",
        tech_stack=["FastAPI", "PostgreSQL", "pgvector"],
    )
    db_session.commit()

    # Cross-tenant Proposal C uploaded in Workspace B
    resp_c = client.post(
        "/api/v1/proposals/ingest",
        headers=h_stu_c,
        files={"file": ("prop_c.pdf", _make_pdf_with_text(shared_text), "application/pdf")},
    )
    assert resp_c.status_code == 201
    prop_c_id = resp_c.json()["id"]
    rep_c_before = client.get(
        f"/api/v1/similarity/proposals/{prop_c_id}?auto_compute=false", headers=h_stu_c
    ).json()
    run_c_before = rep_c_before["run_id"]

    # Student A uploads Proposal 1 in Workspace A
    resp_1 = client.post(
        "/api/v1/proposals/ingest",
        headers=h_stu_a,
        files={"file": ("prop_1.pdf", _make_pdf_with_text(shared_text), "application/pdf")},
    )
    assert resp_1.status_code == 201
    prop_1_id = resp_1.json()["id"]

    rep_1_before = client.get(
        f"/api/v1/similarity/proposals/{prop_1_id}?auto_compute=false", headers=h_stu_a
    ).json()
    assert rep_1_before["status"] == "completed"
    run_1_before = rep_1_before["run_id"]
    archive_matches = [
        m for m in rep_1_before["matches"] if m["target_proposal_id"] == archive.id
    ]
    assert len(archive_matches) == 1

    # Evaluator records a manual verdict on Proposal 1 -> Archive
    verdict_resp = client.patch(
        f"/api/v1/similarity/matches/{archive_matches[0]['id']}/verdict",
        headers=h_eval,
        json={
            "assessment": "evolved_lineage",
            "verdict_note": "Preserved manual lineage rationale.",
        },
    )
    assert verdict_resp.status_code == 200

    # Student B uploads Proposal 2 in Workspace A -> triggers automatic incremental refresh!
    resp_2 = client.post(
        "/api/v1/proposals/ingest",
        headers=h_stu_b,
        files={"file": ("prop_2.pdf", _make_pdf_with_text(shared_text), "application/pdf")},
    )
    assert resp_2.status_code == 201
    prop_2_id = resp_2.json()["id"]

    # (a) Proposal 1's stored report automatically reflects Proposal 2 WITHOUT calling /run
    rep_1_after = client.get(
        f"/api/v1/similarity/proposals/{prop_1_id}?auto_compute=false", headers=h_stu_a
    ).json()
    assert rep_1_after["run_id"] != run_1_before
    assert rep_1_after["auto_refreshed"] is True
    assert rep_1_after["updated_at"] is not None
    target_ids_after = {m["target_proposal_id"] for m in rep_1_after["matches"]}
    assert prop_2_id in target_ids_after

    # (b) Existing manual evaluator verdict on Proposal 1 -> Archive is preserved
    archive_match_after = next(
        m for m in rep_1_after["matches"] if m["target_proposal_id"] == archive.id
    )
    assert archive_match_after["assessment"] == "evolved_lineage"
    assert archive_match_after["verdict_note"] == "Preserved manual lineage rationale."
    assert archive_match_after["decided_by_user_id"] == evaluator.id

    # (c) Cross-tenant Proposal C in Workspace B was NEVER affected
    rep_c_after = client.get(
        f"/api/v1/similarity/proposals/{prop_c_id}?auto_compute=false", headers=h_stu_c
    ).json()
    assert rep_c_after["run_id"] == run_c_before
    assert all(m["target_proposal_id"] != prop_2_id for m in rep_c_after["matches"])
