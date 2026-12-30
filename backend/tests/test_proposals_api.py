from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import WorkspaceRole
from app.services.storage import InMemoryStorageService
from tests.conftest import (
    create_active_team,
    create_authenticated_headers,
    make_fyp_proposal_docx_bytes,
    make_fyp_proposal_pdf_bytes,
)


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["extractor_provider"] == "mock"


def test_unauthenticated_and_raw_dev_header_rejected_with_401(
    client: TestClient,
) -> None:
    assert client.get("/api/v1/proposals").status_code == 401
    raw_header_resp = client.get(
        "/api/v1/proposals",
        headers={"X-Tenant-ID": "univ-alpha", "X-User-ID": "dev-user"},
    )
    assert raw_header_resp.status_code == 401


def test_hard_supervisor_upload_gate_blocks_student_until_supervisor_assigned(
    client: TestClient, db_session: Session
) -> None:
    s_headers, student, ws = create_authenticated_headers(
        db_session,
        email="locked@alpha.edu",
        full_name="Locked Student",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    pdf_bytes = make_fyp_proposal_pdf_bytes()

    # No team -> 409 TEAM_REQUIRED
    no_team = client.post(
        "/api/v1/proposals/ingest",
        headers=s_headers,
        files={"file": ("fyp.pdf", pdf_bytes, "application/pdf")},
    )
    assert no_team.status_code == 409
    assert no_team.json()["detail"]["code"] == "TEAM_REQUIRED"

    # Team without supervisor -> 409 SUPERVISOR_REQUIRED
    team = create_active_team(
        db_session, workspace=ws, lead=student, supervisor=None, team_name="ClinicAtlas"
    )
    no_sup = client.post(
        "/api/v1/proposals/ingest",
        headers=s_headers,
        files={"file": ("fyp.pdf", pdf_bytes, "application/pdf")},
    )
    assert no_sup.status_code == 409
    assert no_sup.json()["detail"]["code"] == "SUPERVISOR_REQUIRED"

    # Assigning supervisor unlocks upload -> 201
    _, sup, _ = create_authenticated_headers(
        db_session,
        email="sup@alpha.edu",
        full_name="Ma'am Asima Afzal",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.SUPERVISOR,
    )
    team.supervisor_user_id = sup.id
    db_session.commit()

    unlocked = client.post(
        "/api/v1/proposals/ingest",
        headers=s_headers,
        files={"file": ("fyp.pdf", pdf_bytes, "application/pdf")},
    )
    assert unlocked.status_code == 201
    assert unlocked.json()["team_id"] == team.id


def test_ingest_pdf_and_retrieve_detail_and_list(
    client: TestClient,
    db_session: Session,
    memory_storage: InMemoryStorageService,
) -> None:
    headers, user, ws = create_authenticated_headers(
        db_session,
        email="student1@alpha.edu",
        full_name="Student One",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    _, sup, _ = create_authenticated_headers(
        db_session,
        email="sup1@alpha.edu",
        full_name="Supervisor One",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.SUPERVISOR,
    )
    create_active_team(db_session, workspace=ws, lead=user, supervisor=sup)

    pdf_bytes = make_fyp_proposal_pdf_bytes()
    response = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={"file": ("fyp_proposal.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 201
    detail = response.json()

    assert detail["status"] == "DNA_EXTRACTED"
    assert detail["tenant_id"] == "univ-alpha"
    assert detail["uploaded_by"] == user.id
    assert detail["page_count"] == 6
    assert detail["storage_key"].startswith("tenants/univ-alpha/proposals/")
    assert memory_storage.object_exists(detail["storage_key"]) is True
    assert detail["dna"] is not None
    assert "Synapse Proposal Intelligence" in detail["dna"]["title"]

    get_resp = client.get(f"/api/v1/proposals/{detail['id']}", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == detail["id"]

    list_resp = client.get("/api/v1/proposals", headers=headers)
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 1


def test_ingest_docx_succeeds_for_tenant_admin(
    client: TestClient, db_session: Session
) -> None:
    headers, _, _ = create_authenticated_headers(
        db_session,
        email="admin@alpha.edu",
        full_name="Tenant Admin",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    docx_bytes = make_fyp_proposal_docx_bytes()
    response = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={
            "file": (
                "smart_campus.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 201
    assert response.json()["status"] == "DNA_EXTRACTED"


def test_supervisor_and_evaluator_cannot_submit_proposals_403(
    client: TestClient, db_session: Session
) -> None:
    pdf_bytes = make_fyp_proposal_pdf_bytes()
    for email, role in (
        ("sup@alpha.edu", WorkspaceRole.SUPERVISOR),
        ("eval@alpha.edu", WorkspaceRole.FACULTY_EVALUATOR),
    ):
        headers, _, _ = create_authenticated_headers(
            db_session,
            email=email,
            full_name="Faculty Member",
            workspace_slug="univ-alpha",
            role=role,
        )
        resp = client.post(
            "/api/v1/proposals/ingest",
            headers=headers,
            files={"file": ("fyp.pdf", pdf_bytes, "application/pdf")},
        )
        assert resp.status_code == 403


def test_team_scoped_student_and_assigned_supervisor_visibility(
    client: TestClient, db_session: Session
) -> None:
    s1_headers, s1, ws = create_authenticated_headers(
        db_session,
        email="s1@alpha.edu",
        full_name="Student Lead",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    teammate_headers, teammate, _ = create_authenticated_headers(
        db_session,
        email="teammate@alpha.edu",
        full_name="Student Teammate",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    outsider_headers, _, _ = create_authenticated_headers(
        db_session,
        email="outsider@alpha.edu",
        full_name="Outsider Student",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    assigned_sup_headers, assigned_sup, _ = create_authenticated_headers(
        db_session,
        email="sup_assigned@alpha.edu",
        full_name="Assigned Supervisor",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.SUPERVISOR,
    )
    other_sup_headers, _, _ = create_authenticated_headers(
        db_session,
        email="sup_other@alpha.edu",
        full_name="Other Supervisor",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.SUPERVISOR,
    )
    eval_headers, _, _ = create_authenticated_headers(
        db_session,
        email="eval@alpha.edu",
        full_name="Faculty Evaluator",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.FACULTY_EVALUATOR,
    )

    create_active_team(
        db_session,
        workspace=ws,
        lead=s1,
        supervisor=assigned_sup,
        extra_members=[teammate],
    )

    created = client.post(
        "/api/v1/proposals/ingest",
        headers=s1_headers,
        files={"file": ("team_prop.pdf", make_fyp_proposal_pdf_bytes(), "application/pdf")},
    )
    assert created.status_code == 201
    prop_id = created.json()["id"]

    # Teammate CAN see the team's proposal; outsider student CANNOT (404)
    assert client.get(f"/api/v1/proposals/{prop_id}", headers=teammate_headers).status_code == 200
    assert client.get("/api/v1/proposals", headers=teammate_headers).json()["total"] == 1
    assert client.get(f"/api/v1/proposals/{prop_id}", headers=outsider_headers).status_code == 404
    assert client.get("/api/v1/proposals", headers=outsider_headers).json()["total"] == 0

    # Assigned supervisor sees it; unassigned supervisor in same tenant does NOT (404)
    assigned_get = client.get(f"/api/v1/proposals/{prop_id}", headers=assigned_sup_headers)
    assert assigned_get.status_code == 200
    assert client.get("/api/v1/proposals", headers=assigned_sup_headers).json()["total"] == 1
    assert client.get(f"/api/v1/proposals/{prop_id}", headers=other_sup_headers).status_code == 404
    assert client.get("/api/v1/proposals", headers=other_sup_headers).json()["total"] == 0

    # Faculty Evaluator sees all tenant proposals
    assert client.get(f"/api/v1/proposals/{prop_id}", headers=eval_headers).status_code == 200


def test_duplicate_sha256_in_same_tenant_creates_new_record_with_warning(
    client: TestClient, db_session: Session
) -> None:
    headers, student, ws = create_authenticated_headers(
        db_session,
        email="dup@alpha.edu",
        full_name="Dup Student",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    _, sup, _ = create_authenticated_headers(
        db_session,
        email="sup_dup@alpha.edu",
        full_name="Sup Dup",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.SUPERVISOR,
    )
    create_active_team(db_session, workspace=ws, lead=student, supervisor=sup)
    pdf_bytes = make_fyp_proposal_pdf_bytes()

    first = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={"file": ("fyp_v1.pdf", pdf_bytes, "application/pdf")},
    )
    assert first.status_code == 201
    first_data = first.json()

    second = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={"file": ("fyp_v2.pdf", pdf_bytes, "application/pdf")},
    )
    assert second.status_code == 201
    second_data = second.json()
    assert second_data["id"] != first_data["id"]
    assert any(
        "duplicate content hash" in w.lower() and first_data["id"] in w
        for w in second_data["dna"]["extraction_metadata"]["warnings"]
    )


def test_cross_tenant_isolation_returns_404_and_hides_from_list(
    client: TestClient, db_session: Session
) -> None:
    alpha_headers, _, _ = create_authenticated_headers(
        db_session,
        email="admin@alpha.edu",
        full_name="Alpha Admin",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    beta_headers, _, _ = create_authenticated_headers(
        db_session,
        email="admin@beta.edu",
        full_name="Beta Admin",
        workspace_slug="univ-beta",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    created = client.post(
        "/api/v1/proposals/ingest",
        headers=alpha_headers,
        files={"file": ("secret.pdf", make_fyp_proposal_pdf_bytes(), "application/pdf")},
    )
    assert created.status_code == 201
    proposal_id = created.json()["id"]

    assert client.get(f"/api/v1/proposals/{proposal_id}", headers=beta_headers).status_code == 404
    assert client.get("/api/v1/proposals", headers=beta_headers).json()["total"] == 0


def test_validation_dynamic_workspace_limit_and_corrupt_file_handling(
    client: TestClient, db_session: Session
) -> None:
    headers, student, ws = create_authenticated_headers(
        db_session,
        email="validator@alpha.edu",
        full_name="Validator Student",
        workspace_slug="univ-tight",
        role=WorkspaceRole.STUDENT_SUBMITTER,
        max_upload_size_mb=1,
    )
    _, sup, _ = create_authenticated_headers(
        db_session,
        email="sup_tight@alpha.edu",
        full_name="Sup Tight",
        workspace_slug="univ-tight",
        role=WorkspaceRole.SUPERVISOR,
    )
    create_active_team(db_session, workspace=ws, lead=student, supervisor=sup)

    assert (
        client.post(
            "/api/v1/proposals/ingest",
            headers=headers,
            files={"file": ("notes.txt", b"hello world", "text/plain")},
        ).status_code
        == 415
    )
    assert (
        client.post(
            "/api/v1/proposals/ingest",
            headers=headers,
            files={"file": ("empty.pdf", b"", "application/pdf")},
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/proposals/ingest",
            headers=headers,
            files={"file": ("huge.pdf", b"x" * (1024 * 1024 + 10), "application/pdf")},
        ).status_code
        == 413
    )
    assert (
        client.post(
            "/api/v1/proposals/ingest",
            headers=headers,
            files={"file": ("corrupt.pdf", b"not-a-pdf-binary", "application/pdf")},
        ).status_code
        == 422
    )
    failed_list = client.get("/api/v1/proposals?status=FAILED", headers=headers)
    assert failed_list.status_code == 200
    assert failed_list.json()["total"] == 1


def test_allow_upload_without_supervisor_flag_bypass_and_strict_default(
    client: TestClient, db_session: Session
) -> None:
    from app.core.config import get_settings
    from tests.conftest import TEST_SETTINGS

    stu_headers, student, ws = create_authenticated_headers(
        db_session,
        email="bypass-stu@alpha.edu",
        full_name="Bypass Student",
        workspace_slug="univ-bypass",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    teamless_headers, _, _ = create_authenticated_headers(
        db_session,
        email="teamless@alpha.edu",
        full_name="Teamless Student",
        workspace_slug="univ-bypass",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    team = create_active_team(
        db_session, workspace=ws, lead=student, supervisor=None, team_name="NoSupTeam"
    )
    pdf_bytes = make_fyp_proposal_pdf_bytes()

    # 1. Default ALLOW_UPLOAD_WITHOUT_SUPERVISOR=False -> strict 409 SUPERVISOR_REQUIRED
    strict_resp = client.post(
        "/api/v1/proposals/ingest",
        headers=stu_headers,
        files={"file": ("strict.pdf", pdf_bytes, "application/pdf")},
    )
    assert strict_resp.status_code == 409
    assert strict_resp.json()["detail"]["code"] == "SUPERVISOR_REQUIRED"
    strict_my = client.get("/api/v1/teams/my", headers=stu_headers).json()
    assert strict_my["allow_upload_without_supervisor"] is False
    assert strict_my["team"]["upload_unlocked"] is False
    strict_ws = client.get("/api/v1/workspaces/current", headers=stu_headers).json()
    assert strict_ws["allow_upload_without_supervisor"] is False

    # 2. Override ALLOW_UPLOAD_WITHOUT_SUPERVISOR=True -> upload succeeds with team_id attached
    bypass_settings = TEST_SETTINGS.model_copy(
        update={"ALLOW_UPLOAD_WITHOUT_SUPERVISOR": True}
    )
    prev_override = client.app.dependency_overrides.get(get_settings)
    client.app.dependency_overrides[get_settings] = lambda: bypass_settings
    try:
        my_bypass = client.get("/api/v1/teams/my", headers=stu_headers).json()
        assert my_bypass["allow_upload_without_supervisor"] is True
        assert my_bypass["team"]["upload_unlocked"] is True
        ws_bypass = client.get("/api/v1/workspaces/current", headers=stu_headers).json()
        assert ws_bypass["allow_upload_without_supervisor"] is True

        # Teamless student is STILL blocked with 409 TEAM_REQUIRED
        no_team = client.post(
            "/api/v1/proposals/ingest",
            headers=teamless_headers,
            files={"file": ("noteam.pdf", pdf_bytes, "application/pdf")},
        )
        assert no_team.status_code == 409
        assert no_team.json()["detail"]["code"] == "TEAM_REQUIRED"

        # Student with team (no supervisor) succeeds -> 201 + team_id linked
        ok_resp = client.post(
            "/api/v1/proposals/ingest",
            headers=stu_headers,
            files={"file": ("bypass.pdf", pdf_bytes, "application/pdf")},
        )
        assert ok_resp.status_code == 201
        data = ok_resp.json()
        assert data["team_id"] == team.id
        assert data["team_name"] == "NoSupTeam"
        assert data["supervisor_name"] is None
        assert data["status"] == "DNA_EXTRACTED"
    finally:
        if prev_override is not None:
            client.app.dependency_overrides[get_settings] = prev_override
        else:
            client.app.dependency_overrides.pop(get_settings, None)
