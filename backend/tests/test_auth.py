from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.rate_limit import auth_rate_limiter
from app.services.auth_service import AuthService
from tests.conftest import TEST_SETTINGS


def test_register_login_and_me_lifecycle(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Muhammad Talha",
            "registration_id": "FYPCS-F26-RG278",
            "email": "talha@student.edu",
            "password": "a-very-strong-passphrase-2026",
            "role": "student_submitter",
        },
    )
    assert reg.status_code == 201
    body = reg.json()
    assert body["user"]["email"] == "talha@student.edu"
    assert body["active_role"] == "student_submitter"
    assert body["active_workspace"]["slug"] == "default-university"
    assert body["active_workspace"]["max_upload_size_mb"] == 50
    assert body["active_workspace"]["min_similarity_score_pct"] == 15

    # Duplicate email rejected with 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Duplicate User",
            "email": "talha@student.edu",
            "password": "another-strong-passphrase-2026",
            "role": "student_submitter",
        },
    )
    assert dup.status_code == 409

    # Login with valid credentials succeeds
    login_resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": "talha@student.edu",
            "password": "a-very-strong-passphrase-2026",
        },
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    # GET /me returns user + workspaces
    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["email"] == "talha@student.edu"
    assert me_resp.json()["active_role"] == "student_submitter"


def test_register_blocks_tenant_admin_and_short_passwords(client: TestClient) -> None:
    admin_attempt = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Self Admin",
            "email": "escalate@student.edu",
            "password": "a-very-strong-passphrase-2026",
            "role": "tenant_admin",
        },
    )
    assert admin_attempt.status_code == 422

    short_pw = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Short Pass",
            "email": "short@student.edu",
            "password": "short",
            "role": "student_submitter",
        },
    )
    assert short_pw.status_code == 422


def test_refresh_rotation_reuse_detection_and_logout(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ayesha Khan",
            "email": "ayesha@student.edu",
            "password": "secure-passphrase-rotation-123",
            "role": "supervisor",
        },
    )
    assert reg.status_code == 201
    refresh_1 = reg.json()["refresh_token"]

    # First refresh rotates token
    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert r2.status_code == 200
    refresh_2 = r2.json()["refresh_token"]
    assert refresh_2 != refresh_1

    # Replaying old refresh_1 triggers family-wide revocation (401)
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert replay.status_code == 401
    assert "reuse" in replay.json()["detail"].lower()

    # Subsequent use of refresh_2 from the compromised family is also rejected
    compromised = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert compromised.status_code == 401

    # Fresh login + explicit logout revokes refresh token
    login_resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": "ayesha@student.edu",
            "password": "secure-passphrase-rotation-123",
        },
    )
    refresh_3 = login_resp.json()["refresh_token"]
    logout_resp = client.post("/api/v1/auth/logout", json={"refresh_token": refresh_3})
    assert logout_resp.status_code == 204
    after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_3})
    assert after_logout.status_code == 401


def test_password_reset_request_confirm_and_session_revocation(
    client: TestClient, db_session: Session
) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Bilal Ahmed",
            "email": "bilal@student.edu",
            "password": "initial-strong-passphrase-99",
            "role": "student_submitter",
        },
    )
    assert reg.status_code == 201
    old_refresh = reg.json()["refresh_token"]

    # Non-existent email still returns uniform 200
    unknown = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "nobody@student.edu"},
    )
    assert unknown.status_code == 200

    # Generate reset token via service to simulate email link delivery
    raw_token = AuthService.request_password_reset(
        db_session, email="bilal@student.edu", settings=TEST_SETTINGS
    )
    assert raw_token is not None

    confirm = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={
            "token": raw_token,
            "new_password": "updated-strong-passphrase-2026",
        },
    )
    assert confirm.status_code == 200

    # Reusing the same reset token fails
    reuse = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={
            "token": raw_token,
            "new_password": "another-strong-passphrase-2026",
        },
    )
    assert reuse.status_code == 400

    # Prior refresh token was revoked on password reset
    stale_refresh = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
    )
    assert stale_refresh.status_code == 401

    # Old password fails, new password succeeds
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bilal@student.edu", "password": "initial-strong-passphrase-99"},
    )
    assert old_login.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": "bilal@student.edu", "password": "updated-strong-passphrase-2026"},
    )
    assert new_login.status_code == 200


def test_auth_rate_limiting_returns_429(client: TestClient) -> None:
    auth_rate_limiter.reset()
    limit = TEST_SETTINGS.AUTH_RATE_LIMIT_REQUESTS
    for _ in range(limit):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "rate@test.edu", "password": "wrong-password-123"},
        )
        assert resp.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "rate@test.edu", "password": "wrong-password-123"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
