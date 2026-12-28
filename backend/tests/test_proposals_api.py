from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.auth import WorkspaceRole
from app.services.storage import InMemoryStorageService
from tests.conftest import (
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
    # Raw X-Tenant-ID header is rejected when ALLOW_DEV_HEADER_AUTH is False
    raw_header_resp = client.get(
        "/api/v1/proposals",
        headers={"X-Tenant-ID": "univ-alpha", "X-User-ID": "dev-user"},
    )
    assert raw_header_resp.status_code == 401


def test_ingest_pdf_and_retrieve_detail_and_list(
    client: TestClient,
    db_session: Session,
    memory_storage: InMemoryStorageService,
) -> None:
    headers, user, _ = create_authenticated_headers(
        db_session,
        email="student1@alpha.edu",
        full_name="Student One",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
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
    listed = list_resp.json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == detail["id"]


def test_ingest_docx_succeeds(client: TestClient, db_session: Session) -> None:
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
    body = response.json()
    assert body["status"] == "DNA_EXTRACTED"
    assert "Smart Campus Energy Forecasting System" in body["dna"]["title"]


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


def test_student_own_team_visibility_vs_evaluator_all_tenant(
    client: TestClient, db_session: Session
) -> None:
    s1_headers, _, _ = create_authenticated_headers(
        db_session,
        email="s1@alpha.edu",
        full_name="Student One",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    s2_headers, _, _ = create_authenticated_headers(
        db_session,
        email="s2@alpha.edu",
        full_name="Student Two",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    eval_headers, _, _ = create_authenticated_headers(
        db_session,
        email="eval@alpha.edu",
        full_name="Faculty Evaluator",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.FACULTY_EVALUATOR,
    )

    created = client.post(
        "/api/v1/proposals/ingest",
        headers=s1_headers,
        files={"file": ("s1.pdf", make_fyp_proposal_pdf_bytes(), "application/pdf")},
    )
    assert created.status_code == 201
    prop_id = created.json()["id"]

    # Student 2 cannot see Student 1's proposal (own-team scope)
    assert client.get(f"/api/v1/proposals/{prop_id}", headers=s2_headers).status_code == 404
    assert client.get("/api/v1/proposals", headers=s2_headers).json()["total"] == 0

    # Faculty Evaluator sees all proposals in the tenant
    assert client.get(f"/api/v1/proposals/{prop_id}", headers=eval_headers).status_code == 200
    assert client.get("/api/v1/proposals", headers=eval_headers).json()["total"] == 1


def test_duplicate_sha256_in_same_tenant_creates_new_record_with_warning(
    client: TestClient, db_session: Session
) -> None:
    headers, _, _ = create_authenticated_headers(
        db_session,
        email="dup@alpha.edu",
        full_name="Dup Student",
        workspace_slug="univ-alpha",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    pdf_bytes = make_fyp_proposal_pdf_bytes()

    first = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={"file": ("fyp_v1.pdf", pdf_bytes, "application/pdf")},
    )
    assert first.status_code == 201
    first_data = first.json()
    assert not any(
        "duplicate content hash" in w.lower()
        for w in first_data["dna"]["extraction_metadata"]["warnings"]
    )

    second = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={"file": ("fyp_v2.pdf", pdf_bytes, "application/pdf")},
    )
    assert second.status_code == 201
    second_data = second.json()
    assert second_data["id"] != first_data["id"]
    assert second_data["sha256_hash"] == first_data["sha256_hash"]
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

    other_get = client.get(f"/api/v1/proposals/{proposal_id}", headers=beta_headers)
    assert other_get.status_code == 404

    other_list = client.get("/api/v1/proposals", headers=beta_headers)
    assert other_list.status_code == 200
    assert other_list.json()["total"] == 0


def test_validation_dynamic_workspace_limit_and_corrupt_file_handling(
    client: TestClient, db_session: Session
) -> None:
    headers, _, _ = create_authenticated_headers(
        db_session,
        email="validator@alpha.edu",
        full_name="Validator Student",
        workspace_slug="univ-tight",
        role=WorkspaceRole.STUDENT_SUBMITTER,
        max_upload_size_mb=1,
    )

    bad_ext = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_ext.status_code == 415

    empty_resp = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_resp.status_code == 400

    # Dynamic workspace limit (1 MB) rejects > 1 MB payload with 413
    oversize_resp = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={"file": ("huge.pdf", b"x" * (1024 * 1024 + 10), "application/pdf")},
    )
    assert oversize_resp.status_code == 413

    corrupt_resp = client.post(
        "/api/v1/proposals/ingest",
        headers=headers,
        files={"file": ("corrupt.pdf", b"not-a-pdf-binary", "application/pdf")},
    )
    assert corrupt_resp.status_code == 422

    failed_list = client.get("/api/v1/proposals?status=FAILED", headers=headers)
    assert failed_list.status_code == 200
    assert failed_list.json()["total"] == 1
    assert failed_list.json()["items"][0]["status"] == "FAILED"
