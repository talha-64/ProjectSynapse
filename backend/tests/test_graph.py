from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Any

import fitz
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.auth import User, Workspace, WorkspaceRole
from app.models.proposal import Proposal, ProposalDNARecord
from app.models.similarity import SimilarityMatch, SimilarityRun
from app.schemas.proposal import ProposalStatus
from app.schemas.proposal_dna import AuthorInfo, ExtractionMetadata, ProposalDNA
from app.services.embedding_service import EmbeddingService
from tests.conftest import (
    TEST_SETTINGS,
    create_active_team,
    create_authenticated_headers,
)


def _make_sample_pdf_bytes() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        (
            "Project Synapse: Multi-Tenant Proposal Intelligence\n\n"
            "Abstract\n"
            "A proposal intelligence platform using FastAPI, PostgreSQL, and Neo4j.\n\n"
            "Problem Statement\n"
            "Manual FYP proposal overlap screening is slow and inconsistent.\n\n"
            "Methodology\n"
            "Extract Proposal DNA, embed with pgvector, and sync lineage to Neo4j."
        ),
    )
    data = doc.tobytes()
    doc.close()
    return data


def _seed_proposal(
    db: Session,
    *,
    workspace: Workspace,
    owner: User,
    team_id: str | None,
    filename: str,
    title: str,
    domain: str,
    tech_stack: list[str],
) -> Proposal:
    dna = ProposalDNA(
        title=title,
        authors=[AuthorInfo(name=owner.full_name)],
        supervisor="Ma'am Asima Afzal",
        domain=domain,
        problem_statement=f"Problem statement for {title} in {domain}.",
        proposed_solution=f"Proposed solution for {title} using {', '.join(tech_stack)}.",
        research_questions=["How can lineage be tracked accurately?"],
        objectives=["Build tenant-scoped proposal lineage graph."],
        key_features=["Proposal DNA", "Neo4j Lineage"],
        tech_stack=tech_stack,
        datasets_or_inputs=["FYP archive"],
        architecture_summary=f"Architecture using {', '.join(tech_stack)}.",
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
        file_size_bytes=1024,
        sha256_hash=hashlib.sha256(f"{workspace.slug}:{filename}:{title}".encode()).hexdigest(),
        storage_key=f"tenants/{workspace.slug}/proposals/test/{filename}",
        status=ProposalStatus.DNA_EXTRACTED,
        page_count=6,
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
    EmbeddingService.embed_proposal(
        db,
        workspace_id=workspace.id,
        proposal_id=prop.id,
        dna=dna,
        settings=TEST_SETTINGS,
    )
    db.commit()
    return prop


def _seed_verified_lineage(
    db: Session,
    *,
    workspace: Workspace,
    source: Proposal,
    target: Proposal,
    evaluator: User,
    assessment: str = "evolved_lineage",
    score: float = 0.78,
    note: str = "Valid evolution adding graph lineage.",
) -> SimilarityMatch:
    run = SimilarityRun(
        workspace_id=workspace.id,
        source_proposal_id=source.id,
        calibration_version=1,
        overall_novelty_score=round((1.0 - score) * 100.0, 1),
        max_archive_overlap=round(score * 100.0, 1),
        max_semantic_score=score,
        max_arch_stack_overlap=60.0,
        candidate_count=1,
        is_stale=False,
    )
    db.add(run)
    db.flush()
    match = SimilarityMatch(
        run_id=run.id,
        workspace_id=workspace.id,
        source_proposal_id=source.id,
        target_proposal_id=target.id,
        composite_score=score,
        semantic_score=score,
        problem_score=score,
        architecture_score=0.6,
        tech_stack_score=0.6,
        graph_lineage_score=0.0,
        shared_phrases_json={"shared_phrases": ["lineage graph"]},
        assessment=assessment,
        verdict_note=note,
        decided_by_user_id=evaluator.id,
        decided_at=datetime.now(timezone.utc),
        calibration_version=1,
    )
    db.add(match)
    db.commit()
    return match


def test_graph_disabled_postgres_fallback_and_rbac_scoping(
    client, db_session: Session
) -> None:
    """NEO4J_ENABLED=False projects scoped graph from PostgreSQL and redacts ancestor-only nodes."""
    stud_a_h, stud_a, ws_a = create_authenticated_headers(
        db_session,
        email="graph_stud_a@uni.edu",
        role=WorkspaceRole.STUDENT_SUBMITTER,
        workspace_slug="graph-ws-a",
        full_name="Student Alpha",
    )
    sup_a_h, sup_a, _ = create_authenticated_headers(
        db_session,
        email="graph_sup_a@uni.edu",
        role=WorkspaceRole.SUPERVISOR,
        workspace_slug="graph-ws-a",
        full_name="Supervisor Alpha",
    )
    stud_b_h, stud_b, _ = create_authenticated_headers(
        db_session,
        email="graph_stud_b@uni.edu",
        role=WorkspaceRole.STUDENT_SUBMITTER,
        workspace_slug="graph-ws-a",
        full_name="Student Beta",
    )
    sup_b_h, sup_b, _ = create_authenticated_headers(
        db_session,
        email="graph_sup_b@uni.edu",
        role=WorkspaceRole.SUPERVISOR,
        workspace_slug="graph-ws-a",
        full_name="Supervisor Beta",
    )
    eval_h, evaluator, _ = create_authenticated_headers(
        db_session,
        email="graph_eval@uni.edu",
        role=WorkspaceRole.FACULTY_EVALUATOR,
        workspace_slug="graph-ws-a",
        full_name="Dr. Evaluator",
    )
    admin_h, _, _ = create_authenticated_headers(
        db_session,
        email="graph_admin@uni.edu",
        role=WorkspaceRole.TENANT_ADMIN,
        workspace_slug="graph-ws-a",
        full_name="Admin One",
    )
    other_ws_h, _, _ = create_authenticated_headers(
        db_session,
        email="graph_other@other.edu",
        role=WorkspaceRole.TENANT_ADMIN,
        workspace_slug="graph-ws-other",
        full_name="Other Tenant Admin",
    )

    team_a = create_active_team(
        db_session,
        workspace=ws_a,
        lead=stud_a,
        supervisor=sup_a,
        team_name="Team Synapse",
    )
    team_b = create_active_team(
        db_session,
        workspace=ws_a,
        lead=stud_b,
        supervisor=sup_b,
        team_name="Team ClinicAtlas",
    )
    archive_team = create_active_team(
        db_session,
        workspace=ws_a,
        lead=evaluator,
        supervisor=sup_b,
        team_name="Archive 2024 Team",
    )

    archive_prop = _seed_proposal(
        db_session,
        workspace=ws_a,
        owner=evaluator,
        team_id=archive_team.id,
        filename="FYP-2024-089.pdf",
        title="Smart Thesis Repository",
        domain="EdTech & Academic Intelligence",
        tech_stack=["FastAPI", "PostgreSQL"],
    )
    prop_a = _seed_proposal(
        db_session,
        workspace=ws_a,
        owner=stud_a,
        team_id=team_a.id,
        filename="FYP-2026-014.pdf",
        title="Project Synapse",
        domain="EdTech & Academic Intelligence",
        tech_stack=["FastAPI", "PostgreSQL", "Neo4j"],
    )
    prop_b = _seed_proposal(
        db_session,
        workspace=ws_a,
        owner=stud_b,
        team_id=team_b.id,
        filename="FYP-2026-022.pdf",
        title="ClinicAtlas",
        domain="Healthcare Diagnostics",
        tech_stack=["React", "PyTorch"],
    )

    _seed_verified_lineage(
        db_session,
        workspace=ws_a,
        source=prop_a,
        target=archive_prop,
        evaluator=evaluator,
    )

    # 1) Student A sees own proposal + redacted archive ancestor only (never Team B)
    resp_stud_a = client.get("/api/v1/graph/lineage", headers=stud_a_h)
    assert resp_stud_a.status_code == 200
    body_a = resp_stud_a.json()
    assert body_a["graph_source"] == "postgres_fallback"
    assert body_a["neo4j_enabled"] is False
    assert body_a["neo4j_status"] == "disabled"
    nodes_a = {n["id"]: n for n in body_a["nodes"]}
    assert set(nodes_a.keys()) == {prop_a.id, archive_prop.id}
    assert prop_b.id not in nodes_a
    # Own node retains attribution
    assert nodes_a[prop_a.id]["is_ancestor_only"] is False
    assert nodes_a[prop_a.id]["team_name"] == "Team Synapse"
    assert nodes_a[prop_a.id]["uploaded_by_name"] == "Student Alpha"
    assert nodes_a[prop_a.id]["supervisor_name"] == "Supervisor Alpha"
    # Ancestor-only node exposes only non-sensitive archive metadata
    anc = nodes_a[archive_prop.id]
    assert anc["is_ancestor_only"] is True
    assert anc["title"] == "Smart Thesis Repository"
    assert anc["domain"] == "EdTech & Academic Intelligence"
    assert anc["tech_stack"] == ["FastAPI", "PostgreSQL"]
    assert anc["uploaded_by_name"] is None
    assert anc["supervisor_name"] is None
    assert anc["team_name"] is None
    assert anc["team_id"] is None
    assert len(body_a["edges"]) == 1
    assert body_a["edges"][0]["shared_stack"] == ["FastAPI", "PostgreSQL"]

    # 2) Supervisor A (assigned to Team A) sees identical scoped slice + redacted ancestor
    resp_sup_a = client.get("/api/v1/graph/lineage", headers=sup_a_h)
    assert resp_sup_a.status_code == 200
    nodes_sup_a = {n["id"]: n for n in resp_sup_a.json()["nodes"]}
    assert set(nodes_sup_a.keys()) == {prop_a.id, archive_prop.id}
    assert nodes_sup_a[archive_prop.id]["uploaded_by_name"] is None
    assert nodes_sup_a[archive_prop.id]["supervisor_name"] is None

    # 3) Supervisor B sees only Team B + Archive Team (assigned to Sup B), NOT Team A
    resp_sup_b = client.get("/api/v1/graph/lineage", headers=sup_b_h)
    assert resp_sup_b.status_code == 200
    nodes_sup_b = {n["id"]: n for n in resp_sup_b.json()["nodes"]}
    assert prop_a.id not in nodes_sup_b
    assert prop_b.id in nodes_sup_b
    assert len(resp_sup_b.json()["edges"]) == 0

    # 4) Student B sees only Team B (0 edges)
    resp_stud_b = client.get("/api/v1/graph/lineage", headers=stud_b_h)
    assert resp_stud_b.status_code == 200
    assert {n["id"] for n in resp_stud_b.json()["nodes"]} == {prop_b.id}
    assert len(resp_stud_b.json()["edges"]) == 0

    # 5) Evaluator & Admin see full Workspace A
    for headers in (eval_h, admin_h):
        resp_full = client.get("/api/v1/graph/lineage", headers=headers)
        assert resp_full.status_code == 200
        full_body = resp_full.json()
        assert {n["id"] for n in full_body["nodes"]} == {
            prop_a.id,
            prop_b.id,
            archive_prop.id,
        }
        assert full_body["counts"]["evolved_from_edges"] == 1
        assert full_body["counts"]["domain_nodes"] == 2

    # 6) Cross-tenant isolation: Workspace B sees zero nodes from Workspace A
    resp_other = client.get("/api/v1/graph/lineage", headers=other_ws_h)
    assert resp_other.status_code == 200
    assert resp_other.json()["nodes"] == []
    assert resp_other.json()["edges"] == []


def test_neo4j_unavailable_is_nonfatal_for_ingest_verdict_and_graph_read(
    client, db_session: Session, monkeypatch
) -> None:
    """When NEO4J_ENABLED=True but Neo4j is down, ingest/verdict/read/sync never 500."""
    enabled_settings = TEST_SETTINGS.model_copy(update={"NEO4J_ENABLED": True})
    client.app.dependency_overrides[get_settings] = lambda: enabled_settings

    def _raise_down(_settings):
        raise RuntimeError("Bolt connection refused")

    monkeypatch.setattr("app.services.graph_service.get_neo4j_client", _raise_down)

    stud_h, stud, ws = create_authenticated_headers(
        db_session,
        email="down_stud@uni.edu",
        role=WorkspaceRole.STUDENT_SUBMITTER,
        workspace_slug="graph-down-ws",
        full_name="Down Student",
    )
    sup_h, sup, _ = create_authenticated_headers(
        db_session,
        email="down_sup@uni.edu",
        role=WorkspaceRole.SUPERVISOR,
        workspace_slug="graph-down-ws",
        full_name="Down Supervisor",
    )
    admin_h, admin, _ = create_authenticated_headers(
        db_session,
        email="down_admin@uni.edu",
        role=WorkspaceRole.TENANT_ADMIN,
        workspace_slug="graph-down-ws",
        full_name="Down Admin",
    )
    create_active_team(
        db_session, workspace=ws, lead=stud, supervisor=sup, team_name="Resilient Team"
    )
    archive = _seed_proposal(
        db_session,
        workspace=ws,
        owner=admin,
        team_id=None,
        filename="archive_down.pdf",
        title="Archive Prior System",
        domain="AI",
        tech_stack=["FastAPI", "PostgreSQL"],
    )

    # 1) Ingest still succeeds (201) despite Neo4j failure
    pdf_bytes = _make_sample_pdf_bytes()
    ingest_resp = client.post(
        "/api/v1/proposals/ingest",
        headers=stud_h,
        files={"file": ("resilient.pdf", pdf_bytes, "application/pdf")},
    )
    assert ingest_resp.status_code == 201
    prop_id = ingest_resp.json()["id"]
    prop = db_session.get(Proposal, prop_id)
    assert prop is not None

    # 2) Verdict update still succeeds (200) despite Neo4j failure
    match = _seed_verified_lineage(
        db_session,
        workspace=ws,
        source=prop,
        target=archive,
        evaluator=admin,
        assessment="distinct",
    )
    verdict_resp = client.patch(
        f"/api/v1/similarity/matches/{match.id}/verdict",
        headers=admin_h,
        json={"assessment": "evolved_lineage", "verdict_note": "Valid lineage"},
    )
    assert verdict_resp.status_code == 200
    assert verdict_resp.json()["assessment"] == "evolved_lineage"

    # 3) Graph read degrades gracefully to PostgreSQL fallback
    graph_resp = client.get("/api/v1/graph/lineage", headers=stud_h)
    assert graph_resp.status_code == 200
    body = graph_resp.json()
    assert body["graph_source"] == "postgres_fallback"
    assert body["neo4j_enabled"] is True
    assert body["neo4j_status"] == "unavailable"
    assert len(body["edges"]) == 1

    # 4) Admin sync returns structured unavailable response (never 500)
    sync_resp = client.post("/api/v1/graph/sync", headers=admin_h)
    assert sync_resp.status_code == 200
    assert sync_resp.json()["neo4j_status"] == "unavailable"


def test_mocked_healthy_neo4j_upserts_verdict_delete_and_sync_rbac(
    client, db_session: Session, monkeypatch
) -> None:
    """Healthy Neo4j client receives upserts/deletes, serves neo4j reads, and enforces sync RBAC."""
    enabled_settings = TEST_SETTINGS.model_copy(update={"NEO4J_ENABLED": True})
    client.app.dependency_overrides[get_settings] = lambda: enabled_settings

    recorded_upserts: list[dict[str, Any]] = []
    recorded_edges: dict[tuple[str, str, str], dict[str, Any]] = {}
    deleted_edges: list[tuple[str, str, str]] = []
    stored_nodes: dict[tuple[str, str], dict[str, Any]] = {}

    class _FakeNeo4jClient:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return None

        def upsert_proposal(self, **kwargs):
            recorded_upserts.append(kwargs)
            stored_nodes[(kwargs["workspace_id"], kwargs["proposal_id"])] = {
                "id": kwargs["proposal_id"],
                "title": kwargs["title"],
                "domain": kwargs["domain"],
                "team_id": kwargs["team_id"],
                "team_name": kwargs["team_name"],
                "uploaded_by_name": kwargs["uploaded_by_name"],
                "supervisor_name": kwargs["supervisor_name"],
                "tech_stack": kwargs["tech_stack"],
                "created_at": kwargs["created_at"],
            }

        def upsert_evolved_from(self, **kwargs):
            key = (
                kwargs["workspace_id"],
                kwargs["source_proposal_id"],
                kwargs["target_proposal_id"],
            )
            recorded_edges[key] = kwargs

        def delete_evolved_from(
            self, *, workspace_id: str, source_proposal_id: str, target_proposal_id: str
        ):
            key = (workspace_id, source_proposal_id, target_proposal_id)
            deleted_edges.append(key)
            recorded_edges.pop(key, None)

        def query_scoped_lineage(
            self, *, workspace_id: str, scoped_proposal_ids: list[str] | None
        ):
            ws_edges = [
                e for (ws_id, _, _), e in recorded_edges.items() if ws_id == workspace_id
            ]
            if scoped_proposal_ids is not None:
                scoped_set = set(scoped_proposal_ids)
                ws_edges = [
                    e for e in ws_edges if e["source_proposal_id"] in scoped_set
                ]
                ancestor_ids = {
                    e["target_proposal_id"]
                    for e in ws_edges
                    if e["target_proposal_id"] not in scoped_set
                }
                visible_ids = scoped_set | ancestor_ids
                node_rows = [
                    {**n, "is_ancestor_only": n["id"] not in scoped_set}
                    for (ws_id, pid), n in stored_nodes.items()
                    if ws_id == workspace_id and pid in visible_ids
                ]
            else:
                node_rows = [
                    {**n, "is_ancestor_only": False}
                    for (ws_id, _), n in stored_nodes.items()
                    if ws_id == workspace_id
                ]

            edge_rows = [
                {
                    "id": e["match_id"],
                    "source_proposal_id": e["source_proposal_id"],
                    "source_title": stored_nodes.get(
                        (workspace_id, e["source_proposal_id"]), {}
                    ).get("title", e["source_proposal_id"]),
                    "target_proposal_id": e["target_proposal_id"],
                    "target_title": stored_nodes.get(
                        (workspace_id, e["target_proposal_id"]), {}
                    ).get("title", e["target_proposal_id"]),
                    "composite_score": e["composite_score"],
                    "shared_stack": e["shared_stack"],
                    "verdict_note": e["verdict_note"],
                    "decided_by_name": e["decided_by_name"],
                    "decided_at": e["decided_at"],
                }
                for e in ws_edges
            ]
            return node_rows, edge_rows

    monkeypatch.setattr(
        "app.services.graph_service.get_neo4j_client", lambda _s: _FakeNeo4jClient()
    )

    stud_h, stud, ws = create_authenticated_headers(
        db_session,
        email="neo_stud@uni.edu",
        role=WorkspaceRole.STUDENT_SUBMITTER,
        workspace_slug="graph-live-ws",
        full_name="Live Student",
    )
    sup_h, sup, _ = create_authenticated_headers(
        db_session,
        email="neo_sup@uni.edu",
        role=WorkspaceRole.SUPERVISOR,
        workspace_slug="graph-live-ws",
        full_name="Live Supervisor",
    )
    eval_h, evaluator, _ = create_authenticated_headers(
        db_session,
        email="neo_eval@uni.edu",
        role=WorkspaceRole.FACULTY_EVALUATOR,
        workspace_slug="graph-live-ws",
        full_name="Live Evaluator",
    )
    admin_h, _, _ = create_authenticated_headers(
        db_session,
        email="neo_admin@uni.edu",
        role=WorkspaceRole.TENANT_ADMIN,
        workspace_slug="graph-live-ws",
        full_name="Live Admin",
    )
    create_active_team(
        db_session, workspace=ws, lead=stud, supervisor=sup, team_name="Live Team"
    )
    archive = _seed_proposal(
        db_session,
        workspace=ws,
        owner=evaluator,
        team_id=None,
        filename="archive_live.pdf",
        title="Archive Neo4j Base",
        domain="AI",
        tech_stack=["FastAPI", "Neo4j"],
    )

    # 1) Ingest upserts Proposal node to Neo4j
    ingest_resp = client.post(
        "/api/v1/proposals/ingest",
        headers=stud_h,
        files={"file": ("live_synapse.pdf", _make_sample_pdf_bytes(), "application/pdf")},
    )
    assert ingest_resp.status_code == 201
    prop_id = ingest_resp.json()["id"]
    assert any(u["proposal_id"] == prop_id for u in recorded_upserts)

    # 2) Evaluator verdict -> evolved_lineage upserts :EVOLVED_FROM edge
    prop = db_session.get(Proposal, prop_id)
    assert prop is not None
    match = _seed_verified_lineage(
        db_session,
        workspace=ws,
        source=prop,
        target=archive,
        evaluator=evaluator,
        assessment="distinct",
    )
    v1 = client.patch(
        f"/api/v1/similarity/matches/{match.id}/verdict",
        headers=eval_h,
        json={"assessment": "evolved_lineage", "verdict_note": "Verified evolution"},
    )
    assert v1.status_code == 200
    assert (ws.id, prop_id, archive.id) in recorded_edges

    # 3) Live Neo4j read for Student redacts ancestor-only attribution
    read_resp = client.get("/api/v1/graph/lineage", headers=stud_h)
    assert read_resp.status_code == 200
    body = read_resp.json()
    assert body["graph_source"] == "neo4j"
    assert body["neo4j_status"] == "connected"
    nodes_by_id = {n["id"]: n for n in body["nodes"]}
    assert nodes_by_id[archive.id]["is_ancestor_only"] is True
    assert nodes_by_id[archive.id]["uploaded_by_name"] is None
    assert nodes_by_id[archive.id]["supervisor_name"] is None
    assert len(body["edges"]) == 1

    # 4) Changing verdict away from evolved_lineage deletes :EVOLVED_FROM edge
    v2 = client.patch(
        f"/api/v1/similarity/matches/{match.id}/verdict",
        headers=eval_h,
        json={"assessment": "distinct", "verdict_note": "Reclassified"},
    )
    assert v2.status_code == 200
    assert (ws.id, prop_id, archive.id) in deleted_edges
    assert (ws.id, prop_id, archive.id) not in recorded_edges

    # 5) POST /api/v1/graph/sync RBAC: 403 for non-admin, 200 for tenant_admin
    for non_admin_h in (stud_h, sup_h, eval_h):
        r = client.post("/api/v1/graph/sync", headers=non_admin_h)
        assert r.status_code == 403

    r_admin = client.post("/api/v1/graph/sync", headers=admin_h)
    assert r_admin.status_code == 200
    assert r_admin.json()["neo4j_status"] == "connected"
    assert r_admin.json()["synced_proposals"] >= 2
