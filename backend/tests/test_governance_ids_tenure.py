from __future__ import annotations

import hashlib

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditEvent
from app.models.auth import User, WorkspaceMembership, WorkspaceRole
from app.models.proposal import Proposal, ProposalDNARecord
from app.models.similarity import ProposalEmbedding, SimilarityMatch, SimilarityRun
from app.models.team import Team, TeamStatus
from app.schemas.proposal import ProposalStatus
from app.schemas.proposal_dna import AuthorInfo, ExtractionMetadata, ProposalDNA
from app.services.embedding_service import EmbeddingService
from app.services.similarity_service import SimilarityService
from tests.conftest import (
    TEST_SETTINGS,
    create_active_team,
    create_authenticated_headers,
)


def _seed_proposal_with_dna(
    db: Session,
    *,
    workspace,
    owner: User,
    team_id: str | None,
    filename: str,
    title: str,
    problem: str,
    solution: str,
    storage=None,
) -> Proposal:
    dna = ProposalDNA(
        title=title,
        authors=[AuthorInfo(name=owner.full_name)],
        supervisor="Ma'am Asima Afzal",
        domain="Cybersecurity",
        problem_statement=problem,
        proposed_solution=solution,
        research_questions=["How can automated threat triage reduce response latency?"],
        objectives=["Build automated cybersecurity threat detection and response."],
        key_features=["Threat detection", "Response verification", "Web dashboard"],
        tech_stack=["Python", "FastAPI", "PostgreSQL", "Machine Learning"],
        datasets_or_inputs=["Public cybersecurity datasets"],
        architecture_summary="FastAPI backend with ML threat classifier and dashboard.",
        extraction_metadata=ExtractionMetadata(
            extractor_provider="mock",
            extractor_model="test-mock",
            schema_version="1.0",
        ),
    )
    storage_key = f"tenants/{workspace.slug}/proposals/test/{filename}"
    if storage is not None:
        storage.upload_bytes(storage_key, b"%PDF-1.4 fake", "application/pdf")

    prop = Proposal(
        tenant_id=workspace.slug,
        uploaded_by=owner.id,
        team_id=team_id,
        original_filename=filename,
        content_type="application/pdf",
        file_size_bytes=1024,
        sha256_hash=hashlib.sha256(f"{workspace.slug}:{filename}:{title}".encode()).hexdigest(),
        storage_key=storage_key,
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
            domain="Cybersecurity",
            dna_payload=dna.model_dump(mode="json"),
            extractor_provider="mock",
            extractor_model="test-mock",
            schema_version="1.0",
        )
    )
    db.flush()
    EmbeddingService.embed_proposal(
        db,
        workspace_id=workspace.id,
        proposal_id=prop.id,
        dna=dna,
        settings=TEST_SETTINGS,
    )
    return prop


def test_faculty_evaluator_sole_writer_for_cohort_id_series_and_auto_signup(
    client, db_session: Session
) -> None:
    """Feature 1: faculty_evaluator manages ID series & IDs; admin gets 403; signup auto-assigns."""
    h_admin, _, ws = create_authenticated_headers(
        db_session,
        email="id-admin@example.edu",
        full_name="Admin User",
        workspace_slug="default-university",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    h_eval, _, _ = create_authenticated_headers(
        db_session,
        email="id-eval@example.edu",
        full_name="Evaluator User",
        workspace_slug="default-university",
        role=WorkspaceRole.FACULTY_EVALUATOR,
        is_convener=False,
    )
    h_stu, stu, _ = create_authenticated_headers(
        db_session,
        email="id-stu@example.edu",
        full_name="Existing Student",
        workspace_slug="default-university",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )

    # Tenant Admin & Student receive 403 on ID series write and manual ID assignment
    admin_series_resp = client.put(
        "/api/v1/governance/id-series",
        headers=h_admin,
        json={
            "prefix": "FYPCS-F26-RG",
            "next_sequence": 245,
            "zero_pad_width": 3,
            "auto_assign_enabled": True,
        },
    )
    assert admin_series_resp.status_code == 403

    admin_assign_resp = client.patch(
        f"/api/v1/governance/students/{stu.id}/registration-id",
        headers=h_admin,
        json={"registration_id": "FYPCS-F26-RG245"},
    )
    assert admin_assign_resp.status_code == 403

    stu_series_resp = client.put(
        "/api/v1/governance/id-series",
        headers=h_stu,
        json={
            "prefix": "FYPCS-F26-RG",
            "next_sequence": 245,
            "zero_pad_width": 3,
            "auto_assign_enabled": True,
        },
    )
    assert stu_series_resp.status_code == 403

    # Invalid prefix format -> 422
    bad_series = client.put(
        "/api/v1/governance/id-series",
        headers=h_eval,
        json={
            "prefix": "BAD PREFIX WITH SPACES!!",
            "next_sequence": 245,
            "zero_pad_width": 3,
        },
    )
    assert bad_series.status_code == 422

    # Faculty Evaluator configures valid Cohort ID Series
    ok_series = client.put(
        "/api/v1/governance/id-series",
        headers=h_eval,
        json={
            "prefix": "FYPCS-F26-RG",
            "next_sequence": 245,
            "zero_pad_width": 3,
            "auto_assign_enabled": True,
        },
    )
    assert ok_series.status_code == 200
    assert ok_series.json()["next_preview"] == "FYPCS-F26-RG245"

    # Pre-assign FYPCS-F26-RG246 manually to test collision-skipping on auto-assign
    manual_ok = client.patch(
        f"/api/v1/governance/students/{stu.id}/registration-id",
        headers=h_eval,
        json={"registration_id": "FYPCS-F26-RG246"},
    )
    assert manual_ok.status_code == 200
    assert manual_ok.json()["registration_id"] == "FYPCS-F26-RG246"

    # New student signup #1 gets FYPCS-F26-RG245
    reg1 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newstu1@example.edu",
            "full_name": "New Student One",
            "password": "StrongPassword!2026",
        },
    )
    assert reg1.status_code == 201
    assert reg1.json()["user"]["registration_id"] == "FYPCS-F26-RG245"

    # New student signup #2 skips pre-existing RG246 and gets FYPCS-F26-RG247
    reg2 = client.post(
        "/api/v1/auth/register",
        json={
            "email": "newstu2@example.edu",
            "full_name": "New Student Two",
            "password": "StrongPassword!2026",
        },
    )
    assert reg2.status_code == 201
    assert reg2.json()["user"]["registration_id"] == "FYPCS-F26-RG247"

    # Duplicate manual ID assignment -> 409 Conflict
    stu1_id = reg1.json()["user"]["id"]
    dup_resp = client.patch(
        f"/api/v1/governance/students/{stu1_id}/registration-id",
        headers=h_eval,
        json={"registration_id": "FYPCS-F26-RG246"},
    )
    assert dup_resp.status_code == 409

    # Audit events recorded
    actions = list(
        db_session.execute(
            select(AuditEvent.action).where(AuditEvent.workspace_id == ws.id)
        ).scalars()
    )
    assert "id_series_updated" in actions
    assert "id_assigned" in actions


def test_admin_fyp_tenure_locks_team_year_and_assigns_immutable_group_numbers(
    client, db_session: Session
) -> None:
    """Features 2 & 3: Admin locks active_fyp_tenure; teams get immutable Group 1, 2, 3."""
    h_admin, _, ws = create_authenticated_headers(
        db_session,
        email="ten-admin@example.edu",
        full_name="Tenure Admin",
        workspace_slug="tenure-ws",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    h_s1, _, _ = create_authenticated_headers(
        db_session,
        email="ten-s1@example.edu",
        full_name="Student One",
        workspace_slug="tenure-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    h_s2, _, _ = create_authenticated_headers(
        db_session,
        email="ten-s2@example.edu",
        full_name="Student Two",
        workspace_slug="tenure-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    h_s3, _, _ = create_authenticated_headers(
        db_session,
        email="ten-s3@example.edu",
        full_name="Student Three",
        workspace_slug="tenure-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )

    # Admin updates active FYP tenure
    upd = client.patch(
        "/api/v1/workspaces/current/settings",
        headers=h_admin,
        json={
            "max_upload_size_mb": 50,
            "min_similarity_score_pct": 15,
            "active_fyp_tenure": "2026–2027",
        },
    )
    assert upd.status_code == 200
    assert upd.json()["settings"]["active_fyp_tenure"] == "2026–2027"

    # Student 1 sends a spoofed cohort -> backend ignores it and stamps "2026–2027" + Group 1
    t1 = client.post(
        "/api/v1/teams",
        headers=h_s1,
        json={"team_name": "Alpha Squad", "cohort": "FakeYear 1999"},
    )
    assert t1.status_code == 201
    assert t1.json()["cohort"] == "2026–2027"
    assert t1.json()["group_number"] == 1
    assert t1.json()["group_label"] == "Group 1"

    # Student 2 creates Group 2
    t2 = client.post(
        "/api/v1/teams",
        headers=h_s2,
        json={"team_name": "Beta Squad"},
    )
    assert t2.status_code == 201
    assert t2.json()["group_number"] == 2
    assert t2.json()["group_label"] == "Group 2"

    # Archive Group 2 -> Student 3 must get Group 3 (immutable, no renumbering)
    team2_row = db_session.execute(
        select(Team).where(Team.id == t2.json()["id"])
    ).scalar_one()
    team2_row.status = TeamStatus.ARCHIVED
    db_session.commit()

    t3 = client.post(
        "/api/v1/teams",
        headers=h_s3,
        json={"team_name": "Gamma Squad"},
    )
    assert t3.status_code == 201
    assert t3.json()["group_number"] == 3
    assert t3.json()["group_label"] == "Group 3"


def test_proposal_deletion_rbac_cascade_peer_refresh_and_supervisor_overlap_read(
    client, db_session: Session, memory_storage
) -> None:
    """Features 4 & 5: Supervisor overlap read RBAC + Admin/Evaluator proposal deletion cascade."""
    h_admin, admin, ws = create_authenticated_headers(
        db_session,
        email="del-admin@example.edu",
        full_name="Delete Admin",
        workspace_slug="del-ws",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    h_eval, _, _ = create_authenticated_headers(
        db_session,
        email="del-eval@example.edu",
        full_name="Delete Evaluator",
        workspace_slug="del-ws",
        role=WorkspaceRole.FACULTY_EVALUATOR,
    )
    h_sup, sup, _ = create_authenticated_headers(
        db_session,
        email="del-sup@example.edu",
        full_name="Assigned Supervisor",
        workspace_slug="del-ws",
        role=WorkspaceRole.SUPERVISOR,
    )
    h_stu_a, stu_a, _ = create_authenticated_headers(
        db_session,
        email="del-stua@example.edu",
        full_name="Student A",
        workspace_slug="del-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    _, stu_b, _ = create_authenticated_headers(
        db_session,
        email="del-stub@example.edu",
        full_name="Student B",
        workspace_slug="del-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    _, stu_c, _ = create_authenticated_headers(
        db_session,
        email="del-stuc@example.edu",
        full_name="Student C",
        workspace_slug="del-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )

    team_a = create_active_team(
        db_session, workspace=ws, lead=stu_a, supervisor=sup, team_name="Team A"
    )
    team_b = create_active_team(
        db_session, workspace=ws, lead=stu_b, supervisor=None, team_name="Team B"
    )
    team_c = create_active_team(
        db_session, workspace=ws, lead=stu_c, supervisor=None, team_name="Team C"
    )

    shared_prob = "Existing intrusion detection tools generate alerts requiring manual triage."
    shared_sol = (
        "Automated agentic cybersecurity platform with ML classification "
        "and response verification."
    )
    p_a = _seed_proposal_with_dna(
        db_session,
        workspace=ws,
        owner=stu_a,
        team_id=team_a.id,
        filename="team_a.pdf",
        title="CyberShield Alpha",
        problem=shared_prob,
        solution=shared_sol,
        storage=memory_storage,
    )
    p_b = _seed_proposal_with_dna(
        db_session,
        workspace=ws,
        owner=stu_b,
        team_id=team_b.id,
        filename="team_b.pdf",
        title="CyberShield Beta",
        problem=shared_prob,
        solution=shared_sol,
        storage=memory_storage,
    )
    p_c = _seed_proposal_with_dna(
        db_session,
        workspace=ws,
        owner=stu_c,
        team_id=team_c.id,
        filename="team_c.pdf",
        title="Organic Farming Sensor Kit",
        problem="Soil moisture sensors drift in greenhouse irrigation.",
        solution="Calibrate capacitive moisture probes with Arduino relays.",
        storage=memory_storage,
    )
    db_session.commit()

    # Run similarity for p_a so p_a <-> p_b overlap match exists
    SimilarityService.run_similarity_for_proposal(
        db_session, workspace=ws, proposal=p_a, settings=TEST_SETTINGS
    )
    db_session.commit()

    # Feature 5: Supervisor CAN inspect overlapping cross-team proposal p_b (200 OK)
    sup_overlap_prop = client.get(f"/api/v1/proposals/{p_b.id}", headers=h_sup)
    assert sup_overlap_prop.status_code == 200
    assert sup_overlap_prop.json()["id"] == p_b.id

    sup_overlap_sim = client.get(
        f"/api/v1/similarity/proposals/{p_b.id}", headers=h_sup
    )
    assert sup_overlap_sim.status_code == 200

    # Student A remains strictly team-scoped (404 on p_b and p_c)
    assert client.get(f"/api/v1/proposals/{p_b.id}", headers=h_stu_a).status_code == 404
    assert client.get(f"/api/v1/proposals/{p_c.id}", headers=h_stu_a).status_code == 404

    # Feature 4: Student & Supervisor get 403 on DELETE /proposals/{id}
    assert client.delete(f"/api/v1/proposals/{p_b.id}", headers=h_stu_a).status_code == 403
    assert client.delete(f"/api/v1/proposals/{p_b.id}", headers=h_sup).status_code == 403

    # Faculty Evaluator deletes p_b with reason -> cascades + refreshes peer p_a + audits
    del_resp = client.delete(
        f"/api/v1/proposals/{p_b.id}?reason=Duplicate%20test%20submission",
        headers=h_eval,
    )
    assert del_resp.status_code == 200
    body = del_resp.json()
    assert body["deleted_proposal_id"] == p_b.id
    assert body["storage_deleted"] is True
    assert body["refreshed_peer_count"] >= 1

    # Verify DB cascade for p_b
    assert (
        db_session.execute(select(Proposal).where(Proposal.id == p_b.id)).scalar_one_or_none()
        is None
    )
    assert (
        db_session.execute(
            select(ProposalEmbedding).where(ProposalEmbedding.proposal_id == p_b.id)
        )
        .scalars()
        .all()
        == []
    )
    assert (
        db_session.execute(
            select(SimilarityMatch).where(
                (SimilarityMatch.source_proposal_id == p_b.id)
                | (SimilarityMatch.target_proposal_id == p_b.id)
            )
        )
        .scalars()
        .all()
        == []
    )

    # Verify AuditEvent logged
    del_audit = db_session.execute(
        select(AuditEvent).where(
            AuditEvent.workspace_id == ws.id,
            AuditEvent.action == "proposal_deleted",
            AuditEvent.target_id == p_b.id,
        )
    ).scalar_one_or_none()
    assert del_audit is not None
    assert del_audit.metadata_json["reason"] == "Duplicate test submission"
    assert del_audit.metadata_json["actor_role"] == "faculty_evaluator"

    # Tenant Admin can also delete p_c cleanly
    del_c = client.delete(f"/api/v1/proposals/{p_c.id}", headers=h_admin)
    assert del_c.status_code == 200
    assert (
        db_session.execute(
            select(SimilarityRun).where(SimilarityRun.source_proposal_id == p_c.id)
        )
        .scalars()
        .all()
        == []
    )
    assert (
        db_session.execute(
            select(WorkspaceMembership).where(WorkspaceMembership.user_id == admin.id)
        ).scalar_one_or_none()
        is not None
    )
