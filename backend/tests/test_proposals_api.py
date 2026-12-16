from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.storage import InMemoryStorageService
from tests.conftest import make_fyp_proposal_docx_bytes, make_fyp_proposal_pdf_bytes


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["extractor_provider"] == "mock"


def test_ingest_pdf_and_retrieve_detail_and_list(
    client: TestClient, memory_storage: InMemoryStorageService
) -> None:
    pdf_bytes = make_fyp_proposal_pdf_bytes()
    response = client.post(
        "/api/v1/proposals/ingest",
        headers={"X-Tenant-ID": "univ-alpha", "X-User-ID": "student-1"},
        files={"file": ("fyp_proposal.pdf", pdf_bytes, "application/pdf")},
    )
    assert response.status_code == 201
    detail = response.json()

    assert detail["status"] == "DNA_EXTRACTED"
    assert detail["tenant_id"] == "univ-alpha"
    assert detail["uploaded_by"] == "student-1"
    assert detail["page_count"] == 6
    assert detail["storage_key"].startswith("tenants/univ-alpha/proposals/")
    assert memory_storage.object_exists(detail["storage_key"]) is True
    assert detail["dna"] is not None
    assert "Synapse Proposal Intelligence" in detail["dna"]["title"]

    # Retrieve single proposal
    get_resp = client.get(
        f"/api/v1/proposals/{detail['id']}",
        headers={"X-Tenant-ID": "univ-alpha"},
    )
    assert get_resp.status_code == 200
    assert get_resp.json()["id"] == detail["id"]

    # List proposals
    list_resp = client.get(
        "/api/v1/proposals",
        headers={"X-Tenant-ID": "univ-alpha"},
    )
    assert list_resp.status_code == 200
    listed = list_resp.json()
    assert listed["total"] == 1
    assert listed["items"][0]["id"] == detail["id"]


def test_ingest_docx_succeeds(client: TestClient) -> None:
    docx_bytes = make_fyp_proposal_docx_bytes()
    response = client.post(
        "/api/v1/proposals/ingest",
        headers={"X-Tenant-ID": "univ-alpha"},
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


def test_duplicate_sha256_in_same_tenant_creates_new_record_with_warning(
    client: TestClient,
) -> None:
    pdf_bytes = make_fyp_proposal_pdf_bytes()

    first = client.post(
        "/api/v1/proposals/ingest",
        headers={"X-Tenant-ID": "univ-alpha"},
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
        headers={"X-Tenant-ID": "univ-alpha"},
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
    client: TestClient,
) -> None:
    pdf_bytes = make_fyp_proposal_pdf_bytes()
    created = client.post(
        "/api/v1/proposals/ingest",
        headers={"X-Tenant-ID": "univ-alpha"},
        files={"file": ("secret.pdf", pdf_bytes, "application/pdf")},
    )
    assert created.status_code == 201
    proposal_id = created.json()["id"]

    # Another tenant cannot read or list univ-alpha's proposal.
    other_get = client.get(
        f"/api/v1/proposals/{proposal_id}",
        headers={"X-Tenant-ID": "univ-beta"},
    )
    assert other_get.status_code == 404

    other_list = client.get(
        "/api/v1/proposals",
        headers={"X-Tenant-ID": "univ-beta"},
    )
    assert other_list.status_code == 200
    assert other_list.json()["total"] == 0


def test_validation_and_corrupt_file_error_handling(client: TestClient) -> None:
    # Unsupported file extension -> 415
    bad_ext = client.post(
        "/api/v1/proposals/ingest",
        headers={"X-Tenant-ID": "univ-alpha"},
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert bad_ext.status_code == 415

    # Empty file -> 400
    empty_resp = client.post(
        "/api/v1/proposals/ingest",
        headers={"X-Tenant-ID": "univ-alpha"},
        files={"file": ("empty.pdf", b"", "application/pdf")},
    )
    assert empty_resp.status_code == 400

    # Corrupt PDF -> 422 and persisted as FAILED in tenant list
    corrupt_resp = client.post(
        "/api/v1/proposals/ingest",
        headers={"X-Tenant-ID": "univ-alpha"},
        files={"file": ("corrupt.pdf", b"not-a-pdf-binary", "application/pdf")},
    )
    assert corrupt_resp.status_code == 422

    failed_list = client.get(
        "/api/v1/proposals?status=FAILED",
        headers={"X-Tenant-ID": "univ-alpha"},
    )
    assert failed_list.status_code == 200
    assert failed_list.json()["total"] == 1
    assert failed_list.json()["items"][0]["status"] == "FAILED"
