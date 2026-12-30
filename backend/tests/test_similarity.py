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
    # Re-embed same proposal and ensure exact 8 non-empty section rows (zero orphans)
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
    assert len(rows) == 8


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
    assert top_match["factor_scores"]["graph_lineage"] is None
    # Verify default 10-factor composite formula (20/15/15/10/5/10/10/10/5/0)
    fs = top_match["factor_scores"]
    default_weights = {
        "semantic": 0.20,
        "problem_statement": 0.15,
        "proposed_solution": 0.15,
        "objectives": 0.10,
        "research_questions": 0.05,
        "key_features": 0.10,
        "architecture": 0.10,
        "tech_stack": 0.10,
        "datasets_inputs": 0.05,
    }
    w_sum = sum(w for k, w in default_weights.items() if fs[k] is not None)
    expected_comp = round(
        sum(fs[k] * w for k, w in default_weights.items() if fs[k] is not None) / w_sum,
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

    # 5. Calibration validation & apply/replay (10-factor)
    valid_ten_weights = {
        "semantic": 0.25,
        "problem_statement": 0.15,
        "proposed_solution": 0.10,
        "objectives": 0.10,
        "research_questions": 0.05,
        "key_features": 0.10,
        "architecture": 0.10,
        "tech_stack": 0.10,
        "datasets_inputs": 0.05,
        "graph_lineage": 0.0,
    }
    # Sum != 100% -> 422
    assert (
        client.patch(
            "/api/v1/workspaces/current/calibration/draft",
            headers=h_eval,
            json={**valid_ten_weights, "semantic": 0.40},
        ).status_code
        == 422
    )
    # graph_lineage > 0 when NEO4J_ENABLED=False -> 422
    assert (
        client.patch(
            "/api/v1/workspaces/current/calibration/draft",
            headers=h_eval,
            json={**valid_ten_weights, "semantic": 0.15, "graph_lineage": 0.10},
        ).status_code
        == 422
    )
    # Student cannot edit calibration -> 403
    assert (
        client.patch(
            "/api/v1/workspaces/current/calibration/draft",
            headers=h_stu_a,
            json=valid_ten_weights,
        ).status_code
        == 403
    )

    # Valid draft -> sets replay_pending = True
    draft_resp = client.patch(
        "/api/v1/workspaces/current/calibration/draft",
        headers=h_admin,
        json=valid_ten_weights,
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

    # (d) Auto-refresh did not emit spurious audit_events (only the explicit verdict event exists)
    audit_actions = [
        ev.action
        for ev in db_session.execute(
            select(AuditEvent).where(AuditEvent.workspace_id == ws_a.id)
        )
        .scalars()
        .all()
    ]
    assert audit_actions == ["similarity.verdict_updated"]


def test_ten_factor_missing_sections_null_renormalization_and_neo4j_proximity(
    client, db_session: Session, monkeypatch
) -> None:
    """Missing DNA sections score as None (zero padding), renormalize, and Neo4j unlocks safely."""
    from app.core.config import get_settings

    h_admin, admin, ws = create_authenticated_headers(
        db_session,
        email="tenf-admin@example.edu",
        full_name="TenFactor Admin",
        workspace_slug="tenf-ws",
        role=WorkspaceRole.TENANT_ADMIN,
    )

    def _seed_custom(filename: str, title: str, rqs: list[str], datasets: list[str]) -> Proposal:
        dna = ProposalDNA(
            title=title,
            authors=[AuthorInfo(name=admin.full_name)],
            supervisor="Ma'am Asima Afzal",
            domain="NLP",
            problem_statement="Disconnected proposal archives miss conceptual overlap.",
            proposed_solution="Use pgvector embeddings and Proposal DNA extraction.",
            research_questions=rqs,
            objectives=["Automate novelty screening for FYP proposals."],
            key_features=["Proposal DNA", "pgvector HNSW"],
            tech_stack=["FastAPI", "PostgreSQL", "pgvector"],
            datasets_or_inputs=datasets,
            architecture_summary="FastAPI gateway with PostgreSQL pgvector.",
            extraction_metadata=ExtractionMetadata(
                extractor_provider="mock",
                extractor_model="test-mock",
                schema_version="1.0",
            ),
        )
        prop = Proposal(
            tenant_id=ws.slug,
            uploaded_by=admin.id,
            team_id=None,
            original_filename=filename,
            content_type="application/pdf",
            file_size_bytes=1024,
            sha256_hash=hashlib.sha256(f"{ws.slug}:{filename}:{title}".encode()).hexdigest(),
            storage_key=f"tenants/{ws.slug}/proposals/test/{filename}",
            status=ProposalStatus.DNA_EXTRACTED,
            page_count=8,
        )
        db_session.add(prop)
        db_session.flush()
        db_session.add(
            ProposalDNARecord(
                proposal_id=prop.id,
                tenant_id=ws.slug,
                title=title,
                domain="NLP",
                dna_payload=dna.model_dump(mode="json"),
                extractor_provider="mock",
                extractor_model="test-mock",
                schema_version="1.0",
            )
        )
        db_session.flush()
        EmbeddingService.embed_proposal(
            db_session,
            workspace_id=ws.id,
            proposal_id=prop.id,
            dna=dna,
            settings=TEST_SETTINGS,
        )
        return prop

    # Proposal 1 omits research_questions and datasets_or_inputs -> must be None, NEVER padded!
    p1 = _seed_custom("p1.pdf", "Sparse Proposal One", rqs=[], datasets=[])
    p2 = _seed_custom(
        "p2.pdf",
        "Complete Proposal Two",
        rqs=["How accurate is semantic retrieval?"],
        datasets=["University FYP corpus"],
    )
    db_session.commit()

    # Verify zero dummy embeddings stored for empty sections of p1
    p1_keys = {
        row.section_key
        for row in db_session.execute(
            select(ProposalEmbedding).where(ProposalEmbedding.proposal_id == p1.id)
        )
        .scalars()
        .all()
    }
    assert "research_questions" not in p1_keys
    assert "datasets_or_inputs" not in p1_keys
    assert "objectives" in p1_keys
    assert "key_features" in p1_keys

    rep = client.get(f"/api/v1/similarity/proposals/{p1.id}", headers=h_admin).json()
    match = next(m for m in rep["matches"] if m["target_proposal_id"] == p2.id)
    fs = match["factor_scores"]
    assert fs["research_questions"] is None
    assert fs["datasets_inputs"] is None
    assert fs["graph_lineage"] is None
    assert fs["semantic"] is not None
    assert fs["objectives"] is not None
    assert fs["key_features"] is not None

    # Enable NEO4J_ENABLED=True -> graph_lineage unlocks in calibration and scores live proximity
    enabled_settings = TEST_SETTINGS.model_copy(update={"NEO4J_ENABLED": True})
    client.app.dependency_overrides[get_settings] = lambda: enabled_settings

    cal_get = client.get("/api/v1/workspaces/current/calibration", headers=h_admin).json()
    assert cal_get["graph_lineage_locked"] is False

    neo_weights = {
        "semantic": 0.20,
        "problem_statement": 0.15,
        "proposed_solution": 0.15,
        "objectives": 0.10,
        "research_questions": 0.05,
        "key_features": 0.05,
        "architecture": 0.10,
        "tech_stack": 0.05,
        "datasets_inputs": 0.05,
        "graph_lineage": 0.10,
    }
    draft_ok = client.patch(
        "/api/v1/workspaces/current/calibration/draft",
        headers=h_admin,
        json=neo_weights,
    )
    assert draft_ok.status_code == 200

    # Mock healthy Neo4j returning direct 1.0 proximity for p2
    monkeypatch.setattr(
        "app.services.graph_service.GraphService.get_lineage_proximity_nonfatal",
        staticmethod(lambda **kwargs: {p2.id: 1.0}),
    )
    apply_ok = client.post("/api/v1/workspaces/current/calibration/apply", headers=h_admin)
    assert apply_ok.status_code == 200

    rep_live = client.get(
        f"/api/v1/similarity/proposals/{p1.id}?auto_compute=false", headers=h_admin
    ).json()
    match_live = next(m for m in rep_live["matches"] if m["target_proposal_id"] == p2.id)
    assert match_live["factor_scores"]["graph_lineage"] == 1.0
    assert match_live["graph_lineage_score"] == 1.0

    # Mock Neo4j offline during re-run -> non-fatal None fallback, zero 500s
    monkeypatch.setattr(
        "app.services.graph_service.GraphService.get_lineage_proximity_nonfatal",
        staticmethod(lambda **kwargs: None),
    )
    rerun_ok = client.post(
        f"/api/v1/similarity/proposals/{p1.id}/run", headers=h_admin
    )
    assert rerun_ok.status_code == 200
    match_off = next(
        m for m in rerun_ok.json()["matches"] if m["target_proposal_id"] == p2.id
    )
    assert match_off["factor_scores"]["graph_lineage"] is None


def test_paraphrased_cybersecurity_proposals_surface_nonzero_overlap_and_factors(
    db_session: Session,
) -> None:
    """Paraphrased domain-overlapping proposals must not collapse to 100% novelty."""
    from app.models.similarity import SimilarityMatch
    from app.services.similarity_service import SimilarityService

    _, admin, ws = create_authenticated_headers(
        db_session,
        email="cyber-admin@example.edu",
        full_name="Cyber Admin",
        workspace_slug="cyber-ws",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    ws.min_similarity_score_pct = 15
    db_session.add(ws)
    db_session.flush()

    meta = ExtractionMetadata(
        extractor_provider="mock",
        extractor_model="test-mock",
        schema_version="1.0",
    )

    cybershield_dna = ProposalDNA(
        title=(
            "CyberShield AI: An Agentic Artificial Intelligence-Based Intrusion Detection "
            "and Response System for Autonomous Cyber Threat Analysis and Intelligent Defense"
        ),
        authors=[AuthorInfo(name="Student A")],
        supervisor="Supervisor A",
        domain="Artificial Intelligence / Cybersecurity / Network Security / Agentic AI",
        problem_statement=(
            "Existing intrusion detection tools can identify suspicious network activities "
            "and generate alerts, but investigating, prioritizing, responding to, and "
            "verifying security incidents requires manual intervention."
        ),
        proposed_solution=(
            "An integrated cybersecurity system combining network monitoring (Zeek and Suricata), "
            "ML-based intrusion classification, risk assessment, and an Agentic AI component "
            "that selects authorized defensive actions and verifies outcomes via a web dashboard."
        ),
        research_questions=[],
        objectives=[
            "Collect network telemetry and security alerts using Zeek and Suricata.",
            "Train Machine Learning models for classifying malicious network activities.",
            "Implement an Agentic AI component for policy-compliant defensive response.",
            "Verify post-response outcomes and visualize incidents on a web dashboard.",
        ],
        key_features=[
            "Network Monitoring (Zeek and Suricata)",
            "ML-based Intrusion Classification",
            "Risk Assessment Module",
            "Agentic AI Decision-Making",
            "Controlled Response Engine",
            "Response Verification",
            "Web-based Dashboard",
        ],
        tech_stack=["Zeek", "Suricata", "Machine Learning", "PostgreSQL", "Docker"],
        datasets_or_inputs=["CICIDS2017", "CSE-CIC-IDS2018", "UNSW-NB15"],
        architecture_summary=(
            "Centralized application where network logs and alerts are analyzed by an ML model, "
            "assigned risk states, processed by an Agentic AI policy layer, executed by a "
            "response engine, verified for outcome success, and visualized on a web dashboard."
        ),
        extraction_metadata=meta,
    )

    cybertwin_dna = ProposalDNA(
        title=(
            "AI CYBER-TWIN: An AI-Powered Hospital Cyber-Resilience Digital Twin for "
            "Threat Detection, Attack-Path Analysis and Response Simulation"
        ),
        authors=[AuthorInfo(name="Student B")],
        supervisor="Supervisor A",
        domain="Artificial Intelligence / Cybersecurity / Healthcare / Digital Twin",
        problem_statement=(
            "Hospitals contain interconnected technical and clinical systems. Existing "
            "cybersecurity controls (firewalls, IDS/IPS, SIEM) provide alerts, but security "
            "teams lack context to assess impact, compare response options, and verify "
            "residual risk reduction."
        ),
        proposed_solution=(
            "An AI-powered Digital Twin modeling hospital assets as a graph with a closed "
            "cyber-resilience loop using ML-based anomaly detection and a controlled agentic "
            "AI layer for what-if defensive response simulation and policy-compliant verification."
        ),
        research_questions=[
            "Can AI/ML analysis reliably identify abnormal behavior in hospital telemetry?",
            "Can post-response verification confirm that defensive actions reduced modeled risk?",
        ],
        objectives=[
            "Construct a synthetic virtual hospital Digital Twin state model.",
            "Develop AI/ML capabilities for anomaly detection and contextual threat analysis.",
            "Implement a controlled multi-agent workflow for incident response and verification.",
            "Develop a React-based SOC/Digital Twin dashboard.",
        ],
        key_features=[
            "Contextual threat detection",
            "Attack-path analysis",
            "Simulated clinical-impact assessment",
            "What-if response simulation",
            "Post-response verification",
            "Agentic AI workflow",
            "React-based SOC dashboard",
        ],
        tech_stack=["React", "Graph algorithms", "Machine Learning", "Agentic AI"],
        datasets_or_inputs=[
            "Synthetic hospital assets",
            "Synthetic network/security events",
            "Public cybersecurity datasets",
        ],
        architecture_summary=(
            "Intelligence and simulation layer positioned above conventional security controls "
            "ingesting security telemetry into a Digital Twin state model, attack-path engine, "
            "risk analysis, and multi-agent workflow for policy enforcement and verification."
        ),
        extraction_metadata=meta,
    )

    def _persist(filename: str, dna: ProposalDNA) -> Proposal:
        prop = Proposal(
            tenant_id=ws.slug,
            uploaded_by=admin.id,
            team_id=None,
            original_filename=filename,
            content_type="application/pdf",
            file_size_bytes=2048,
            sha256_hash=hashlib.sha256(f"{ws.slug}:{filename}".encode()).hexdigest(),
            storage_key=f"tenants/{ws.slug}/proposals/test/{filename}",
            status=ProposalStatus.DNA_EXTRACTED,
            page_count=12,
        )
        db_session.add(prop)
        db_session.flush()
        db_session.add(
            ProposalDNARecord(
                proposal_id=prop.id,
                tenant_id=ws.slug,
                title=dna.title[:512],
                domain=dna.domain[:128],
                dna_payload=dna.model_dump(mode="json"),
                extractor_provider="mock",
                extractor_model="test-mock",
                schema_version="1.0",
            )
        )
        db_session.flush()
        EmbeddingService.embed_proposal(
            db_session,
            workspace_id=ws.id,
            proposal_id=prop.id,
            dna=dna,
            settings=TEST_SETTINGS,
        )
        return prop

    p_shield = _persist("CyberShield AI_FYP_Proposal 2.pdf", cybershield_dna)
    p_twin = _persist("AI_CYBER-TWIN_Hospital_Cyber-Resilience_FYP_Proposal.pdf", cybertwin_dna)
    db_session.commit()

    # Verify zero-padding preservation: empty research_questions on CyberShield has no embedding
    shield_emb_keys = {
        row.section_key
        for row in db_session.execute(
            select(ProposalEmbedding).where(ProposalEmbedding.proposal_id == p_shield.id)
        )
        .scalars()
        .all()
    }
    assert "research_questions" not in shield_emb_keys

    run_shield = SimilarityService.run_similarity_for_proposal(
        db_session, workspace=ws, proposal=p_shield, settings=TEST_SETTINGS
    )
    run_twin = SimilarityService.run_similarity_for_proposal(
        db_session, workspace=ws, proposal=p_twin, settings=TEST_SETTINGS
    )
    db_session.commit()

    for run, expected_target_id in ((run_shield, p_twin.id), (run_twin, p_shield.id)):
        assert run.overall_novelty_score < 100.0
        assert run.max_archive_overlap > 0.0
        assert run.max_semantic_score > 0.0

        matches = (
            db_session.execute(
                select(SimilarityMatch).where(SimilarityMatch.run_id == run.id)
            )
            .scalars()
            .all()
        )
        pair_match = next(
            (m for m in matches if m.target_proposal_id == expected_target_id), None
        )
        assert pair_match is not None
        assert pair_match.factor_scores_json["semantic"] > 0.0
        assert pair_match.factor_scores_json["problem_statement"] is not None
        assert pair_match.factor_scores_json["proposed_solution"] is not None
        assert pair_match.factor_scores_json["objectives"] is not None
        assert pair_match.factor_scores_json["key_features"] is not None
        assert pair_match.factor_scores_json["architecture"] is not None
        assert pair_match.factor_scores_json["research_questions"] is None
        assert "Machine Learning" in pair_match.shared_phrases_json.get("shared_tools", [])
        assert isinstance(pair_match.shared_phrases_json.get("shared_concepts", []), list)
        assert isinstance(pair_match.shared_phrases_json.get("shared_datasets", []), list)
