from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.audit import AuditEvent
from app.models.auth import WorkspaceRole
from tests.conftest import create_active_team, create_authenticated_headers


def test_team_join_code_lifecycle_constraints_and_rotation(
    client: TestClient, db_session: Session
) -> None:
    lead_headers, _, ws = create_authenticated_headers(
        db_session,
        email="lead@univ.edu",
        full_name="Muhammad Talha",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    m2_headers, _, _ = create_authenticated_headers(
        db_session,
        email="m2@univ.edu",
        full_name="Ahmad Yaqoob",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    m3_headers, _, _ = create_authenticated_headers(
        db_session,
        email="m3@univ.edu",
        full_name="Muhammad Yousaf",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    m4_headers, _, _ = create_authenticated_headers(
        db_session,
        email="m4@univ.edu",
        full_name="Sara Malik",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    m5_headers, _, _ = create_authenticated_headers(
        db_session,
        email="m5@univ.edu",
        full_name="Bilal Ahmed",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    other_ws_student_headers, _, _ = create_authenticated_headers(
        db_session,
        email="outsider@other.edu",
        full_name="Other Tenant Student",
        workspace_slug="other-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )

    # 1. Create team -> auto-generates XXXX-XXXX join code and starts in 'forming'
    created = client.post(
        "/api/v1/teams",
        headers=lead_headers,
        json={"team_name": "Project Synapse", "cohort": "Fall 2026"},
    )
    assert created.status_code == 201
    team = created.json()
    assert team["status"] == "forming"
    assert team["upload_unlocked"] is False
    assert team["join_code_enabled"] is True
    assert team["is_lead"] is True
    code = team["join_code"]
    assert len(code) == 9 and code[4] == "-"

    # Same student cannot create a second active team -> 409
    assert (
        client.post(
            "/api/v1/teams",
            headers=lead_headers,
            json={"team_name": "Second Team", "cohort": "Fall 2026"},
        ).status_code
        == 409
    )

    # Invalid code or cross-workspace code -> 404
    assert (
        client.post(
            "/api/v1/teams/join",
            headers=m2_headers,
            json={"join_code": "NOPE-9999"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/teams/join",
            headers=other_ws_student_headers,
            json={"join_code": code},
        ).status_code
        == 404
    )

    # 2. Teammate joins using lowercase code without hyphen -> transitions to awaiting_supervisor
    joined = client.post(
        "/api/v1/teams/join",
        headers=m2_headers,
        json={"join_code": code.replace("-", "").lower()},
    )
    assert joined.status_code == 200
    assert joined.json()["status"] == "awaiting_supervisor"
    assert joined.json()["accepted_member_count"] == 2
    assert joined.json()["upload_unlocked"] is False

    # Repeated join by same student -> 409 ALREADY_IN_TEAM (no duplicate team_members row)
    dup_join = client.post(
        "/api/v1/teams/join",
        headers=m2_headers,
        json={"join_code": code},
    )
    assert dup_join.status_code == 409

    # 3. Non-lead member cannot rotate or disable join code -> 403
    assert (
        client.post(
            f"/api/v1/teams/{team['id']}/join-code/rotate",
            headers=m2_headers,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/teams/{team['id']}/join-code",
            headers=m2_headers,
            json={"enabled": False},
        ).status_code
        == 403
    )

    # 4. Lead disables code -> joining returns 409 JOIN_CODE_DISABLED
    disabled = client.patch(
        f"/api/v1/teams/{team['id']}/join-code",
        headers=lead_headers,
        json={"enabled": False},
    )
    assert disabled.status_code == 200
    assert disabled.json()["join_code_enabled"] is False

    blocked = client.post(
        "/api/v1/teams/join",
        headers=m3_headers,
        json={"join_code": code},
    )
    assert blocked.status_code == 409

    # Re-enable and rotate code -> old code returns 404, new code succeeds
    assert (
        client.patch(
            f"/api/v1/teams/{team['id']}/join-code",
            headers=lead_headers,
            json={"enabled": True},
        ).status_code
        == 200
    )
    rotated = client.post(
        f"/api/v1/teams/{team['id']}/join-code/rotate",
        headers=lead_headers,
    )
    assert rotated.status_code == 200
    new_code = rotated.json()["join_code"]
    assert new_code != code

    assert (
        client.post(
            "/api/v1/teams/join",
            headers=m3_headers,
            json={"join_code": code},
        ).status_code
        == 404
    )

    # Fill team to max_team_size=4, then 5th student receives 409 TEAM_FULL
    assert (
        client.post(
            "/api/v1/teams/join",
            headers=m3_headers,
            json={"join_code": new_code},
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/teams/join",
            headers=m4_headers,
            json={"join_code": new_code},
        ).status_code
        == 200
    )
    full_resp = client.post(
        "/api/v1/teams/join",
        headers=m5_headers,
        json={"join_code": new_code},
    )
    assert full_resp.status_code == 409

    # Verify AuditEvents logged for join, toggle, and rotation
    actions = set(
        db_session.execute(
            select(AuditEvent.action).where(AuditEvent.workspace_id == ws.id)
        )
        .scalars()
        .all()
    )
    assert "team.joined_by_code" in actions
    assert "team.code_rotated" in actions
    assert "team.code_toggled" in actions


def test_seeded_code_with_zero_and_i_and_supervisor_assigned_roster_isolation(
    client: TestClient, db_session: Session
) -> None:
    sup1_headers, sup1, ws = create_authenticated_headers(
        db_session,
        email="sup1@univ.edu",
        full_name="Ma'am Asima Afzal",
        workspace_slug="roster-ws",
        role=WorkspaceRole.SUPERVISOR,
    )
    sup2_headers, sup2, _ = create_authenticated_headers(
        db_session,
        email="sup2@univ.edu",
        full_name="Dr. Sana Mir",
        workspace_slug="roster-ws",
        role=WorkspaceRole.SUPERVISOR,
    )
    _, lead1, _ = create_authenticated_headers(
        db_session,
        email="lead1@univ.edu",
        full_name="Muhammad Talha",
        workspace_slug="roster-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    joiner_headers, _, _ = create_authenticated_headers(
        db_session,
        email="joiner@univ.edu",
        full_name="Ayesha Noor",
        workspace_slug="roster-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    _, lead2, _ = create_authenticated_headers(
        db_session,
        email="lead2@univ.edu",
        full_name="Sara Malik",
        workspace_slug="roster-ws",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )

    # Team 1 uses seeded-style code containing 'I' and '0' (CLIN-2026)
    team1 = create_active_team(
        db_session,
        workspace=ws,
        lead=lead1,
        supervisor=sup1,
        team_name="ClinicAtlas",
        join_code="CLIN-2026",
    )
    team2 = create_active_team(
        db_session,
        workspace=ws,
        lead=lead2,
        supervisor=sup2,
        team_name="AccessPath",
        join_code="ACCE-2026",
    )

    # Student joins via seeded code containing I and 0
    join_resp = client.post(
        "/api/v1/teams/join",
        headers=joiner_headers,
        json={"join_code": "clin-2026"},
    )
    assert join_resp.status_code == 200
    assert join_resp.json()["team_name"] == "ClinicAtlas"

    # Supervisor 1 sees ONLY team1 and its 2 students; team2 returns 404
    sup1_roster = client.get("/api/v1/teams/assigned", headers=sup1_headers)
    assert sup1_roster.status_code == 200
    data = sup1_roster.json()
    assert [t["id"] for t in data["teams"]] == [team1.id]
    assert {s["email"] for s in data["students"]} == {
        "lead1@univ.edu",
        "joiner@univ.edu",
    }

    assert (
        client.get(f"/api/v1/teams/assigned/{team1.id}", headers=sup1_headers).status_code
        == 200
    )
    assert (
        client.get(f"/api/v1/teams/assigned/{team2.id}", headers=sup1_headers).status_code
        == 404
    )
    # Supervisor 2 sees ONLY team2
    sup2_roster = client.get("/api/v1/teams/assigned", headers=sup2_headers).json()
    assert [t["id"] for t in sup2_roster["teams"]] == [team2.id]

    # Non-supervisor calling /teams/assigned gets 403
    assert (
        client.get("/api/v1/teams/assigned", headers=joiner_headers).status_code == 403
    )


def test_staff_provisioning_convener_governance_and_separate_roster_visibility(
    client: TestClient, db_session: Session
) -> None:
    admin_headers, _, ws = create_authenticated_headers(
        db_session,
        email="admin@univ.edu",
        full_name="Ma'am Zobia Zafar",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.TENANT_ADMIN,
    )
    convener_headers, _, _ = create_authenticated_headers(
        db_session,
        email="convener@univ.edu",
        full_name="Dr. Hira Nadeem",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.FACULTY_EVALUATOR,
        is_convener=True,
    )
    non_convener_headers, _, _ = create_authenticated_headers(
        db_session,
        email="eval@univ.edu",
        full_name="Touseef Javaid",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.FACULTY_EVALUATOR,
        is_convener=False,
    )
    s1_headers, s1, _ = create_authenticated_headers(
        db_session,
        email="s1@univ.edu",
        full_name="Muhammad Talha",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )
    _, s2, _ = create_authenticated_headers(
        db_session,
        email="s2@univ.edu",
        full_name="Ayesha Noor",
        workspace_slug="cs-fyp",
        role=WorkspaceRole.STUDENT_SUBMITTER,
    )

    # Admin cannot set is_convener=True on supervisor -> 422
    assert (
        client.post(
            "/api/v1/workspaces/current/staff",
            headers=admin_headers,
            json={
                "full_name": "Invalid Convener",
                "email": "bad@univ.edu",
                "role": "supervisor",
                "is_convener": True,
            },
        ).status_code
        == 422
    )

    # Admin provisions a Supervisor
    sup_resp = client.post(
        "/api/v1/workspaces/current/staff",
        headers=admin_headers,
        json={
            "full_name": "Ma'am Asima Afzal",
            "email": "asima@univ.edu",
            "role": "supervisor",
            "is_convener": False,
        },
    )
    assert sup_resp.status_code == 201
    sup_user_id = sup_resp.json()["staff"]["user_id"]

    # s1 creates a team; s2 remains unassigned (teamless)
    team_resp = client.post(
        "/api/v1/teams",
        headers=s1_headers,
        json={"team_name": "ClinicAtlas", "cohort": "Fall 2026"},
    )
    team_id = team_resp.json()["id"]

    # Non-convener evaluator reads /governance/roster (separate teams & students, incl. s2)
    ro = client.get("/api/v1/governance/roster", headers=non_convener_headers)
    assert ro.status_code == 200
    roster = ro.json()
    assert roster["can_edit"] is False
    assert len(roster["teams"]) == 1
    assert roster["teams"][0]["lead_name"] == "Muhammad Talha"
    assert len(roster["students"]) == 2
    by_email = {s["email"]: s for s in roster["students"]}
    assert by_email["s1@univ.edu"]["team_name"] == "ClinicAtlas"
    assert by_email["s2@univ.edu"]["team_id"] is None
    assert by_email["s2@univ.edu"]["team_name"] is None

    # Non-convener evaluator still gets 403 on writes
    assert (
        client.patch(
            f"/api/v1/governance/teams/{team_id}/supervisor",
            headers=non_convener_headers,
            json={"supervisor_user_id": sup_user_id},
        ).status_code
        == 403
    )

    # Convener assigns supervisor -> team becomes active & student roster reflects supervisor
    assigned = client.patch(
        f"/api/v1/governance/teams/{team_id}/supervisor",
        headers=convener_headers,
        json={"supervisor_user_id": sup_user_id},
    )
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "active"

    # Convener assigns unique Registration ID to s1; duplicate on s2 returns 409
    id1 = client.patch(
        f"/api/v1/governance/students/{s1.id}/registration-id",
        headers=convener_headers,
        json={"registration_id": "FYPCS-F26-RG278"},
    )
    assert id1.status_code == 200
    assert id1.json()["supervisor_name"] == "Ma'am Asima Afzal"

    assert (
        client.patch(
            f"/api/v1/governance/students/{s2.id}/registration-id",
            headers=convener_headers,
            json={"registration_id": "fypcs-f26-rg278"},
        ).status_code
        == 409
    )

    events = set(
        db_session.execute(
            select(AuditEvent.action).where(AuditEvent.workspace_id == ws.id)
        )
        .scalars()
        .all()
    )
    assert "staff_provisioned" in events
    assert "supervisor_assigned" in events
    assert "registration_id_updated" in events
