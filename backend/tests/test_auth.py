from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.rate_limit import auth_rate_limiter
from app.models.auth import WorkspaceRole
from app.services.auth_service import AuthService
from tests.conftest import TEST_SETTINGS, create_authenticated_headers


def test_student_only_register_login_and_me_lifecycle(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Muhammad Talha",
            "email": "talha@student.edu",
            "password": "a-very-strong-passphrase-2026",
        },
    )
    assert reg.status_code == 201
    body = reg.json()
    assert body["user"]["email"] == "talha@student.edu"
    assert body["user"]["registration_id"] is None
    assert body["user"]["must_change_password"] is False
    assert body["active_role"] == "student_submitter"
    assert body["active_workspace"]["slug"] == "default-university"
    assert body["active_workspace"]["max_upload_size_mb"] == 50
    assert body["active_workspace"]["min_similarity_score_pct"] == 15
    assert body["active_workspace"]["min_team_size"] == 2
    assert body["active_workspace"]["max_team_size"] == 4

    # Duplicate email rejected with 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Duplicate User",
            "email": "talha@student.edu",
            "password": "another-strong-passphrase-2026",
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

    me_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["email"] == "talha@student.edu"
    assert me_resp.json()["active_role"] == "student_submitter"


def test_register_rejects_role_override_registration_id_and_short_passwords(
    client: TestClient,
) -> None:
    role_attempt = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Self Admin",
            "email": "escalate@student.edu",
            "password": "a-very-strong-passphrase-2026",
            "role": "tenant_admin",
        },
    )
    assert role_attempt.status_code == 422

    reg_id_attempt = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Self ID",
            "email": "selfid@student.edu",
            "password": "a-very-strong-passphrase-2026",
            "registration_id": "FAKE-ID-001",
        },
    )
    assert reg_id_attempt.status_code == 422

    short_pw = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Short Pass",
            "email": "short@student.edu",
            "password": "short",
        },
    )
    assert short_pw.status_code == 422


def test_first_login_password_change_blocks_workspace_until_completed(
    client: TestClient, db_session: Session
) -> None:
    headers, user, _ = create_authenticated_headers(
        db_session,
        email="newstaff@univ.edu",
        full_name="Dr. New Staff",
        workspace_slug="default-university",
        role=WorkspaceRole.SUPERVISOR,
        must_change_password=True,
    )

    # Workspace-scoped endpoints are blocked with 403 PASSWORD_CHANGE_REQUIRED
    blocked_ws = client.get("/api/v1/workspaces/current", headers=headers)
    assert blocked_ws.status_code == 403
    assert blocked_ws.json()["detail"]["code"] == "PASSWORD_CHANGE_REQUIRED"

    blocked_props = client.get("/api/v1/proposals", headers=headers)
    assert blocked_props.status_code == 403

    # /auth/me still works so the UI can read must_change_password=True
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["must_change_password"] is True

    # Completing first-login password change clears flag and unlocks workspace
    changed = client.post(
        "/api/v1/auth/first-login-password",
        headers=headers,
        json={
            "current_password": "test-strong-passphrase-2026",
            "new_password": "my-brand-new-strong-password-99",
        },
    )
    assert changed.status_code == 200
    assert changed.json()["user"]["must_change_password"] is False
    fresh_token = changed.json()["access_token"]

    unlocked = client.get(
        "/api/v1/workspaces/current",
        headers={"Authorization": f"Bearer {fresh_token}"},
    )
    assert unlocked.status_code == 200
    assert user.id == changed.json()["user"]["id"]


def test_refresh_rotation_reuse_detection_and_logout(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Ayesha Khan",
            "email": "ayesha@student.edu",
            "password": "secure-passphrase-rotation-123",
        },
    )
    assert reg.status_code == 201
    refresh_1 = reg.json()["refresh_token"]

    r2 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert r2.status_code == 200
    refresh_2 = r2.json()["refresh_token"]
    assert refresh_2 != refresh_1

    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_1})
    assert replay.status_code == 401
    assert "reuse" in replay.json()["detail"].lower()

    compromised = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_2})
    assert compromised.status_code == 401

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


def test_password_reset_clears_must_change_password_and_revokes_sessions(
    client: TestClient, db_session: Session
) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Bilal Ahmed",
            "email": "bilal@student.edu",
            "password": "initial-strong-passphrase-99",
        },
    )
    assert reg.status_code == 201
    old_refresh = reg.json()["refresh_token"]

    unknown = client.post(
        "/api/v1/auth/password-reset/request",
        json={"email": "nobody@student.edu"},
    )
    assert unknown.status_code == 200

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

    reuse = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={
            "token": raw_token,
            "new_password": "another-strong-passphrase-2026",
        },
    )
    assert reuse.status_code == 400

    stale_refresh = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": old_refresh}
    )
    assert stale_refresh.status_code == 401

    new_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "bilal@student.edu",
            "password": "updated-strong-passphrase-2026",
        },
    )
    assert new_login.status_code == 200
    assert new_login.json()["user"]["must_change_password"] is False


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
