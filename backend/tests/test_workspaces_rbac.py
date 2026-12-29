from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.auth import User, Workspace, WorkspaceMembership, WorkspaceRole
from tests.conftest import TEST_SETTINGS


def _seed_user_and_workspace(
    db: Session,
    *,
    email: str,
    full_name: str,
    slug: str,
    role: WorkspaceRole,
) -> tuple[User, Workspace, str]:
    ws = db.query(Workspace).filter(Workspace.slug == slug).first()
    if ws is None:
        ws = Workspace(
            slug=slug,
            name=f"Workspace {slug}",
            description="Test tenant workspace",
            max_upload_size_mb=50,
            min_similarity_score_pct=15,
        )
        db.add(ws)
        db.flush()

    user = db.query(User).filter(User.email == email).first()
    if user is None:
        user = User(
            email=email,
            full_name=full_name,
            password_hash=hash_password("strong-passphrase-12345"),
            is_active=True,
        )
        db.add(user)
        db.flush()

    membership = WorkspaceMembership(user_id=user.id, workspace_id=ws.id, role=role)
    db.add(membership)
    db.commit()

    token = create_access_token(
        user_id=user.id,
        email=user.email,
        workspace_id=ws.id,
        workspace_slug=ws.slug,
        role=role,
        settings=TEST_SETTINGS,
    )
    return user, ws, token


def test_list_and_switch_workspaces_enforces_membership(
    client: TestClient, db_session: Session
) -> None:
    user, ws_alpha, token = _seed_user_and_workspace(
        db_session,
        email="multi@univ.edu",
        full_name="Ma'am Asima Afzal",
        slug="univ-alpha",
        role=WorkspaceRole.SUPERVISOR,
    )
    _, ws_beta, _ = _seed_user_and_workspace(
        db_session,
        email="multi@univ.edu",
        full_name="Ma'am Asima Afzal",
        slug="univ-beta",
        role=WorkspaceRole.FACULTY_EVALUATOR,
    )
    # Create an unrelated workspace user does not belong to
    ws_gamma = Workspace(slug="univ-gamma", name="Gamma", description="Isolated")
    db_session.add(ws_gamma)
    db_session.commit()

    listed = client.get(
        "/api/v1/workspaces",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert listed.status_code == 200
    assert listed.json()["total"] == 2
    slugs = {item["slug"] for item in listed.json()["items"]}
    assert slugs == {"univ-alpha", "univ-beta"}

    # Switch to authorized workspace ws_beta
    switched = client.post(
        f"/api/v1/workspaces/{ws_beta.id}/switch",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert switched.status_code == 200
    assert switched.json()["active_workspace"]["slug"] == "univ-beta"
    assert switched.json()["active_role"] == "faculty_evaluator"

    # Switching to unauthorized workspace ws_gamma returns 403
    forbidden = client.post(
        f"/api/v1/workspaces/{ws_gamma.id}/switch",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert forbidden.status_code == 403
    assert ws_alpha.id != ws_gamma.id


def test_rbac_matrix_and_admin_only_settings_update(
    client: TestClient, db_session: Session
) -> None:
    _, _, admin_token = _seed_user_and_workspace(
        db_session,
        email="admin@univ.edu",
        full_name="Dr. Hira Khan",
        slug="cs-dept",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    _, _, student_token = _seed_user_and_workspace(
        db_session,
        email="student@univ.edu",
        full_name="Muhammad Talha",
        slug="cs-dept",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    _, _, evaluator_token = _seed_user_and_workspace(
        db_session,
        email="eval@univ.edu",
        full_name="Touseef Javaid",
        slug="cs-dept",
        role=WorkspaceRole.FACULTY_EVALUATOR,
    )

    # Non-admin can read RBAC matrix (can_manage_settings=False)
    student_rbac = client.get(
        "/api/v1/workspaces/current/rbac",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert student_rbac.status_code == 200
    assert student_rbac.json()["can_manage_settings"] is False
    assert len(student_rbac.json()["permissions"]) == 7

    # Student & Faculty Evaluator are blocked from updating settings (403)
    for tok in (student_token, evaluator_token):
        denied = client.patch(
            "/api/v1/workspaces/current/settings",
            headers={"Authorization": f"Bearer {tok}"},
            json={"max_upload_size_mb": 30, "min_similarity_score_pct": 25},
        )
        assert denied.status_code == 403

    # Tenant Admin can update settings and changes persist
    updated = client.patch(
        "/api/v1/workspaces/current/settings",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"max_upload_size_mb": 35, "min_similarity_score_pct": 20},
    )
    assert updated.status_code == 200
    assert updated.json()["can_manage_settings"] is True
    assert updated.json()["settings"]["max_upload_size_mb"] == 35
    assert updated.json()["settings"]["min_similarity_score_pct"] == 20

    reloaded = client.get(
        "/api/v1/workspaces/current",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert reloaded.status_code == 200
    assert reloaded.json()["max_upload_size_mb"] == 35
    assert reloaded.json()["min_similarity_score_pct"] == 20
