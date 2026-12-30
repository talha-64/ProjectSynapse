from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings
from app.models.auth import User, Workspace
from app.models.proposal import Proposal, ProposalDNARecord
from app.models.similarity import SimilarityMatch
from app.models.team import Team
from app.schemas.graph import (
    GraphDomainBucket,
    GraphLineageEdge,
    GraphLineageResponse,
    GraphProposalNode,
    GraphSummaryCounts,
    GraphSyncResponse,
)
from app.schemas.proposal import ProposalStatus
from app.schemas.proposal_dna import ProposalDNA
from app.schemas.similarity import SimilarityAssessment

if TYPE_CHECKING:
    from app.core.deps import WorkspaceContext

logger = logging.getLogger(__name__)


def _extract_tech_stack(dna_rec: ProposalDNARecord | None) -> list[str]:
    if dna_rec is None or not isinstance(dna_rec.dna_payload, dict):
        return []
    raw = dna_rec.dna_payload.get("tech_stack")
    if not isinstance(raw, list):
        return []
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in raw:
        val = str(item).strip()
        if val and val.lower() not in seen:
            seen.add(val.lower())
            cleaned.append(val)
    return cleaned


def _shared_stack(stack_a: list[str], stack_b: list[str]) -> list[str]:
    b_map = {item.lower(): item for item in stack_b}
    shared: list[str] = []
    seen: set[str] = set()
    for item in stack_a:
        key = item.lower()
        if key in b_map and key not in seen:
            seen.add(key)
            shared.append(item)
    return shared


def _parse_iso_dt(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, str) and value.strip():
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


class Neo4jClient:
    """Thin, parameterized Neo4j Bolt wrapper for tenant-scoped lineage projections."""

    def __init__(self, settings: Settings) -> None:
        from neo4j import GraphDatabase

        self._database = settings.NEO4J_DATABASE
        self._driver = GraphDatabase.driver(
            settings.NEO4J_URI,
            auth=(settings.NEO4J_USER, settings.NEO4J_PASSWORD),
            connection_timeout=settings.NEO4J_TIMEOUT_SECONDS,
        )

    def close(self) -> None:
        try:
            self._driver.close()
        except Exception:  # noqa: BLE001
            pass

    def __enter__(self) -> Neo4jClient:
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def upsert_proposal(
        self,
        *,
        workspace_id: str,
        proposal_id: str,
        title: str,
        domain: str,
        team_id: str | None,
        team_name: str | None,
        uploaded_by_name: str | None,
        supervisor_name: str | None,
        tech_stack: list[str],
        created_at: str | None,
    ) -> None:
        cypher = """
        MERGE (p:Proposal {id: $proposal_id, workspace_id: $workspace_id})
        SET p.title = $title,
            p.domain = $domain,
            p.team_id = $team_id,
            p.team_name = $team_name,
            p.uploaded_by_name = $uploaded_by_name,
            p.supervisor_name = $supervisor_name,
            p.tech_stack = $tech_stack,
            p.created_at = $created_at
        WITH p
        MERGE (d:Domain {name: $domain, workspace_id: $workspace_id})
        MERGE (p)-[:IN_DOMAIN]->(d)
        WITH p
        FOREACH (_ IN CASE WHEN $team_id IS NOT NULL THEN [1] ELSE [] END |
            MERGE (t:Team {id: $team_id, workspace_id: $workspace_id})
            SET t.name = coalesce($team_name, t.name)
            MERGE (t)-[:SUBMITTED]->(p)
        )
        WITH p
        UNWIND $tech_stack AS tech_name
        MERGE (ts:TechStack {name: tech_name, workspace_id: $workspace_id})
        MERGE (p)-[:USES_TECH]->(ts)
        """
        with self._driver.session(database=self._database) as session:
            session.run(
                cypher,
                workspace_id=workspace_id,
                proposal_id=proposal_id,
                title=title,
                domain=domain,
                team_id=team_id,
                team_name=team_name,
                uploaded_by_name=uploaded_by_name,
                supervisor_name=supervisor_name,
                tech_stack=tech_stack,
                created_at=created_at,
            ).consume()

    def upsert_evolved_from(
        self,
        *,
        workspace_id: str,
        match_id: str,
        source_proposal_id: str,
        target_proposal_id: str,
        composite_score: float,
        shared_stack: list[str],
        verdict_note: str | None,
        decided_by_name: str | None,
        decided_at: str | None,
    ) -> None:
        cypher = """
        MERGE (src:Proposal {id: $source_proposal_id, workspace_id: $workspace_id})
        MERGE (tgt:Proposal {id: $target_proposal_id, workspace_id: $workspace_id})
        MERGE (src)-[r:EVOLVED_FROM]->(tgt)
        SET r.match_id = $match_id,
            r.composite_score = $composite_score,
            r.shared_stack = $shared_stack,
            r.verdict_note = $verdict_note,
            r.decided_by_name = $decided_by_name,
            r.decided_at = $decided_at
        """
        with self._driver.session(database=self._database) as session:
            session.run(
                cypher,
                workspace_id=workspace_id,
                match_id=match_id,
                source_proposal_id=source_proposal_id,
                target_proposal_id=target_proposal_id,
                composite_score=float(composite_score),
                shared_stack=shared_stack,
                verdict_note=verdict_note,
                decided_by_name=decided_by_name,
                decided_at=decided_at,
            ).consume()

    def delete_evolved_from(
        self,
        *,
        workspace_id: str,
        source_proposal_id: str,
        target_proposal_id: str,
    ) -> None:
        cypher = """
        MATCH (src:Proposal {id: $source_proposal_id, workspace_id: $workspace_id})
              -[r:EVOLVED_FROM]->
              (tgt:Proposal {id: $target_proposal_id, workspace_id: $workspace_id})
        DELETE r
        """
        with self._driver.session(database=self._database) as session:
            session.run(
                cypher,
                workspace_id=workspace_id,
                source_proposal_id=source_proposal_id,
                target_proposal_id=target_proposal_id,
            ).consume()

    def delete_proposal(
        self,
        *,
        workspace_id: str,
        proposal_id: str,
    ) -> None:
        cypher = """
        MATCH (p:Proposal {id: $proposal_id, workspace_id: $workspace_id})
        DETACH DELETE p
        """
        with self._driver.session(database=self._database) as session:
            session.run(
                cypher,
                workspace_id=workspace_id,
                proposal_id=proposal_id,
            ).consume()

    def query_scoped_lineage(
        self,
        *,
        workspace_id: str,
        scoped_proposal_ids: list[str] | None,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Query visible Proposal nodes and :EVOLVED_FROM edges scoped to workspace_id."""
        with self._driver.session(database=self._database) as session:
            if scoped_proposal_ids is None:
                node_rows = session.run(
                    """
                    MATCH (p:Proposal {workspace_id: $workspace_id})
                    RETURN p.id AS id,
                           p.title AS title,
                           p.domain AS domain,
                           p.team_id AS team_id,
                           p.team_name AS team_name,
                           p.uploaded_by_name AS uploaded_by_name,
                           p.supervisor_name AS supervisor_name,
                           coalesce(p.tech_stack, []) AS tech_stack,
                           p.created_at AS created_at,
                           false AS is_ancestor_only
                    """,
                    workspace_id=workspace_id,
                ).data()
                edge_rows = session.run(
                    """
                    MATCH (src:Proposal {workspace_id: $workspace_id})
                          -[r:EVOLVED_FROM]->
                          (tgt:Proposal {workspace_id: $workspace_id})
                    RETURN coalesce(r.match_id, src.id + '->' + tgt.id) AS id,
                           src.id AS source_proposal_id,
                           coalesce(src.title, src.id) AS source_title,
                           tgt.id AS target_proposal_id,
                           coalesce(tgt.title, tgt.id) AS target_title,
                           coalesce(r.composite_score, 0.0) AS composite_score,
                           coalesce(r.shared_stack, []) AS shared_stack,
                           r.verdict_note AS verdict_note,
                           r.decided_by_name AS decided_by_name,
                           r.decided_at AS decided_at
                    """,
                    workspace_id=workspace_id,
                ).data()
                return node_rows, edge_rows

            if not scoped_proposal_ids:
                return [], []

            edge_rows = session.run(
                """
                MATCH (src:Proposal {workspace_id: $workspace_id})
                      -[r:EVOLVED_FROM]->
                      (tgt:Proposal {workspace_id: $workspace_id})
                WHERE src.id IN $scoped_ids
                RETURN coalesce(r.match_id, src.id + '->' + tgt.id) AS id,
                       src.id AS source_proposal_id,
                       coalesce(src.title, src.id) AS source_title,
                       tgt.id AS target_proposal_id,
                       coalesce(tgt.title, tgt.id) AS target_title,
                       coalesce(r.composite_score, 0.0) AS composite_score,
                       coalesce(r.shared_stack, []) AS shared_stack,
                       r.verdict_note AS verdict_note,
                       r.decided_by_name AS decided_by_name,
                       r.decided_at AS decided_at
                """,
                workspace_id=workspace_id,
                scoped_ids=scoped_proposal_ids,
            ).data()
            ancestor_ids = sorted(
                {
                    str(row["target_proposal_id"])
                    for row in edge_rows
                    if str(row["target_proposal_id"]) not in scoped_proposal_ids
                }
            )
            all_ids = sorted(set(scoped_proposal_ids) | set(ancestor_ids))
            node_rows = session.run(
                """
                MATCH (p:Proposal {workspace_id: $workspace_id})
                WHERE p.id IN $all_ids
                RETURN p.id AS id,
                       p.title AS title,
                       p.domain AS domain,
                       p.team_id AS team_id,
                       p.team_name AS team_name,
                       p.uploaded_by_name AS uploaded_by_name,
                       p.supervisor_name AS supervisor_name,
                       coalesce(p.tech_stack, []) AS tech_stack,
                       p.created_at AS created_at,
                       NOT (p.id IN $scoped_ids) AS is_ancestor_only
                """,
                workspace_id=workspace_id,
                all_ids=all_ids,
                scoped_ids=scoped_proposal_ids,
            ).data()
            return node_rows, edge_rows

    def query_lineage_proximity(
        self,
        *,
        workspace_id: str,
        source_proposal_id: str,
        candidate_ids: list[str],
    ) -> dict[str, float]:
        """Compute bounded :EVOLVED_FROM proximity (1.0 direct, 0.5 2-hop, 0.0 none)."""
        if not candidate_ids:
            return {}
        with self._driver.session(database=self._database) as session:
            rows = session.run(
                """
                MATCH (src:Proposal {id: $source_id, workspace_id: $workspace_id})
                MATCH (cand:Proposal {workspace_id: $workspace_id})
                WHERE cand.id IN $candidate_ids
                OPTIONAL MATCH direct = (src)-[:EVOLVED_FROM]-(cand)
                OPTIONAL MATCH twohop = (src)-[:EVOLVED_FROM*2]-(cand)
                RETURN cand.id AS target_id,
                       CASE
                           WHEN direct IS NOT NULL THEN 1.0
                           WHEN twohop IS NOT NULL THEN 0.5
                           ELSE 0.0
                       END AS proximity
                """,
                workspace_id=workspace_id,
                source_id=source_proposal_id,
                candidate_ids=candidate_ids,
            ).data()
        result: dict[str, float] = {cid: 0.0 for cid in candidate_ids}
        for row in rows:
            tid = str(row["target_id"])
            prox = float(row.get("proximity") or 0.0)
            if prox > result.get(tid, 0.0):
                result[tid] = max(0.0, min(1.0, prox))
        return result


def get_neo4j_client(settings: Settings) -> Neo4jClient:
    """Factory for Neo4jClient (monkeypatchable in unit tests)."""
    return Neo4jClient(settings)


def _latest_verified_lineage_matches(
    db: Session,
    workspace_id: str,
    *,
    source_proposal_ids: list[str] | None = None,
) -> list[SimilarityMatch]:
    """Return latest manually decided matches whose current assessment is evolved_lineage."""
    stmt = (
        select(SimilarityMatch)
        .where(
            SimilarityMatch.workspace_id == workspace_id,
            SimilarityMatch.decided_by_user_id.is_not(None),
        )
        .order_by(SimilarityMatch.decided_at.desc(), SimilarityMatch.created_at.desc())
    )
    if source_proposal_ids is not None:
        if not source_proposal_ids:
            return []
        stmt = stmt.where(SimilarityMatch.source_proposal_id.in_(source_proposal_ids))

    rows = db.execute(stmt).scalars().all()
    latest_by_pair: dict[tuple[str, str], SimilarityMatch] = {}
    for row in rows:
        key = (row.source_proposal_id, row.target_proposal_id)
        if key not in latest_by_pair:
            latest_by_pair[key] = row

    return [
        m
        for m in latest_by_pair.values()
        if m.assessment == SimilarityAssessment.EVOLVED_LINEAGE.value
    ]


def _build_counts_and_domains(
    nodes: list[GraphProposalNode],
    edges: list[GraphLineageEdge],
) -> tuple[GraphSummaryCounts, list[GraphDomainBucket]]:
    team_ids = {n.team_id for n in nodes if n.team_id and not n.is_ancestor_only}
    tech_set = {t.lower() for n in nodes for t in n.tech_stack if t.strip()}
    domain_counter: Counter[str] = Counter()
    for n in nodes:
        domain_name = (n.domain or "General").strip() or "General"
        domain_counter[domain_name] += 1

    domains = [
        GraphDomainBucket(domain=dom, proposal_count=cnt)
        for dom, cnt in sorted(domain_counter.items(), key=lambda kv: (-kv[1], kv[0]))
    ]
    counts = GraphSummaryCounts(
        proposal_nodes=len(nodes),
        team_nodes=len(team_ids),
        tech_stack_nodes=len(tech_set),
        domain_nodes=len(domains),
        evolved_from_edges=len(edges),
    )
    return counts, domains


class GraphService:
    """Non-fatal Neo4j sync and role/team-scoped lineage graph projection service."""

    @staticmethod
    def _load_proposal_sync_payload(
        db: Session,
        proposal: Proposal,
        dna: ProposalDNA | None = None,
    ) -> dict[str, Any]:
        dna_rec = proposal.dna_record
        if dna is not None:
            title = dna.title
            domain = dna.domain
            tech_stack = [t.strip() for t in dna.tech_stack if t and t.strip()]
        else:
            title = dna_rec.title if dna_rec else proposal.original_filename
            domain = dna_rec.domain if dna_rec else "General"
            tech_stack = _extract_tech_stack(dna_rec)

        team_name: str | None = None
        supervisor_name: str | None = None
        uploader_name: str | None = None

        team = (
            db.execute(select(Team).where(Team.id == proposal.team_id)).scalar_one_or_none()
            if proposal.team_id
            else None
        )
        if team is not None:
            team_name = team.team_name

        user_ids = {
            uid
            for uid in (proposal.uploaded_by, team.supervisor_user_id if team else None)
            if uid
        }
        if user_ids:
            u_map = {
                u.id: u.full_name
                for u in db.execute(select(User).where(User.id.in_(user_ids))).scalars().all()
            }
            uploader_name = u_map.get(proposal.uploaded_by)
            if team and team.supervisor_user_id:
                supervisor_name = u_map.get(team.supervisor_user_id)

        return {
            "proposal_id": proposal.id,
            "title": title,
            "domain": domain or "General",
            "team_id": proposal.team_id,
            "team_name": team_name,
            "uploaded_by_name": uploader_name,
            "supervisor_name": supervisor_name,
            "tech_stack": tech_stack,
            "created_at": proposal.created_at.isoformat() if proposal.created_at else None,
        }

    @staticmethod
    def sync_proposal_nonfatal(
        db: Session,
        *,
        workspace_id: str,
        proposal: Proposal,
        dna: ProposalDNA | None,
        settings: Settings,
    ) -> bool:
        """Upsert Proposal/Team/Domain/TechStack into Neo4j; never raises."""
        if not settings.NEO4J_ENABLED:
            return False
        try:
            payload = GraphService._load_proposal_sync_payload(db, proposal, dna=dna)
            with get_neo4j_client(settings) as client:
                client.upsert_proposal(workspace_id=workspace_id, **payload)
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Non-fatal Neo4j proposal sync failed for proposal %s: %s",
                proposal.id,
                exc,
            )
            return False

    @staticmethod
    def sync_verdict_lineage_nonfatal(
        db: Session,
        *,
        workspace_id: str,
        match: SimilarityMatch,
        decided_by_name: str | None,
        settings: Settings,
    ) -> bool:
        """Upsert or delete :EVOLVED_FROM edge based on match.assessment; never raises."""
        if not settings.NEO4J_ENABLED:
            return False
        try:
            with get_neo4j_client(settings) as client:
                if match.assessment == SimilarityAssessment.EVOLVED_LINEAGE.value:
                    src_prop = db.execute(
                        select(Proposal)
                        .options(joinedload(Proposal.dna_record))
                        .where(Proposal.id == match.source_proposal_id)
                    ).scalar_one_or_none()
                    tgt_prop = db.execute(
                        select(Proposal)
                        .options(joinedload(Proposal.dna_record))
                        .where(Proposal.id == match.target_proposal_id)
                    ).scalar_one_or_none()
                    if src_prop is not None:
                        client.upsert_proposal(
                            workspace_id=workspace_id,
                            **GraphService._load_proposal_sync_payload(db, src_prop),
                        )
                    if tgt_prop is not None:
                        client.upsert_proposal(
                            workspace_id=workspace_id,
                            **GraphService._load_proposal_sync_payload(db, tgt_prop),
                        )
                    src_stack = _extract_tech_stack(src_prop.dna_record if src_prop else None)
                    tgt_stack = _extract_tech_stack(tgt_prop.dna_record if tgt_prop else None)
                    client.upsert_evolved_from(
                        workspace_id=workspace_id,
                        match_id=match.id,
                        source_proposal_id=match.source_proposal_id,
                        target_proposal_id=match.target_proposal_id,
                        composite_score=match.composite_score,
                        shared_stack=_shared_stack(src_stack, tgt_stack),
                        verdict_note=match.verdict_note,
                        decided_by_name=decided_by_name,
                        decided_at=match.decided_at.isoformat() if match.decided_at else None,
                    )
                else:
                    client.delete_evolved_from(
                        workspace_id=workspace_id,
                        source_proposal_id=match.source_proposal_id,
                        target_proposal_id=match.target_proposal_id,
                    )
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Non-fatal Neo4j verdict sync failed for match %s: %s",
                match.id,
                exc,
            )
            return False

    @staticmethod
    def delete_proposal_nonfatal(
        *,
        workspace_id: str,
        proposal_id: str,
        settings: Settings,
    ) -> bool:
        """Delete a Proposal node and its edges from Neo4j; never raises if disabled/offline."""
        if not settings.NEO4J_ENABLED:
            return False
        try:
            with get_neo4j_client(settings) as client:
                client.delete_proposal(
                    workspace_id=workspace_id,
                    proposal_id=proposal_id,
                )
            return True
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Non-fatal Neo4j proposal delete failed for proposal %s: %s",
                proposal_id,
                exc,
            )
            return False

    @staticmethod
    def get_lineage_proximity_nonfatal(
        *,
        workspace_id: str,
        source_proposal_id: str,
        candidate_ids: list[str],
        settings: Settings,
    ) -> dict[str, float] | None:
        """Query Neo4j :EVOLVED_FROM proximity for candidate proposals; never raises.

        Returns `None` when Neo4j is disabled or temporarily unreachable so the
        10-factor scorer cleanly excludes `graph_lineage` and re-normalizes over
        available factors.
        """
        if not settings.NEO4J_ENABLED or not candidate_ids:
            return None
        try:
            with get_neo4j_client(settings) as client:
                return client.query_lineage_proximity(
                    workspace_id=workspace_id,
                    source_proposal_id=source_proposal_id,
                    candidate_ids=candidate_ids,
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Non-fatal Neo4j proximity query failed for proposal %s: %s",
                source_proposal_id,
                exc,
            )
            return None

    @staticmethod
    def sync_workspace_to_neo4j(
        db: Session,
        *,
        workspace: Workspace,
        settings: Settings,
    ) -> GraphSyncResponse:
        """Idempotently sync all DNA_EXTRACTED proposals and verified lineage edges to Neo4j."""
        if not settings.NEO4J_ENABLED:
            return GraphSyncResponse(
                neo4j_status="disabled",
                synced_proposals=0,
                synced_edges=0,
                message="Neo4j sync is disabled (NEO4J_ENABLED=false).",
            )

        proposals = (
            db.execute(
                select(Proposal)
                .options(joinedload(Proposal.dna_record))
                .where(
                    Proposal.tenant_id == workspace.slug,
                    Proposal.status == ProposalStatus.DNA_EXTRACTED,
                )
            )
            .scalars()
            .all()
        )
        proposals_by_id = {p.id: p for p in proposals}
        lineage_matches = _latest_verified_lineage_matches(db, workspace.id)

        decider_ids = {m.decided_by_user_id for m in lineage_matches if m.decided_by_user_id}
        deciders = (
            {
                u.id: u.full_name
                for u in db.execute(select(User).where(User.id.in_(decider_ids))).scalars().all()
            }
            if decider_ids
            else {}
        )

        try:
            with get_neo4j_client(settings) as client:
                for prop in proposals:
                    client.upsert_proposal(
                        workspace_id=workspace.id,
                        **GraphService._load_proposal_sync_payload(db, prop),
                    )
                synced_edges = 0
                for match in lineage_matches:
                    src = proposals_by_id.get(match.source_proposal_id)
                    tgt = proposals_by_id.get(match.target_proposal_id)
                    if src is None or tgt is None:
                        continue
                    client.upsert_evolved_from(
                        workspace_id=workspace.id,
                        match_id=match.id,
                        source_proposal_id=match.source_proposal_id,
                        target_proposal_id=match.target_proposal_id,
                        composite_score=match.composite_score,
                        shared_stack=_shared_stack(
                            _extract_tech_stack(src.dna_record),
                            _extract_tech_stack(tgt.dna_record),
                        ),
                        verdict_note=match.verdict_note,
                        decided_by_name=deciders.get(match.decided_by_user_id or ""),
                        decided_at=match.decided_at.isoformat() if match.decided_at else None,
                    )
                    synced_edges += 1
            return GraphSyncResponse(
                neo4j_status="connected",
                synced_proposals=len(proposals),
                synced_edges=synced_edges,
                message=(
                    f"Synced {len(proposals)} proposal(s) and "
                    f"{synced_edges} :EVOLVED_FROM edge(s) to Neo4j."
                ),
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Neo4j workspace sync failed for workspace %s: %s", workspace.id, exc
            )
            return GraphSyncResponse(
                neo4j_status="unavailable",
                synced_proposals=0,
                synced_edges=0,
                message=f"Neo4j is currently unreachable: {exc}",
            )

    @staticmethod
    def _project_from_postgres(
        db: Session,
        *,
        workspace: Workspace,
        scoped_proposals: list[Proposal],
        is_tenant_wide: bool,
        neo4j_enabled: bool,
        neo4j_status: str,
        status_message: str | None,
    ) -> GraphLineageResponse:
        from app.services.ingestion import hydrate_proposal_attribution

        scoped_ids = [p.id for p in scoped_proposals]
        lineage_matches = _latest_verified_lineage_matches(
            db,
            workspace.id,
            source_proposal_ids=None if is_tenant_wide else scoped_ids,
        )

        scoped_set = set(scoped_ids)
        ancestor_ids = sorted(
            {
                m.target_proposal_id
                for m in lineage_matches
                if m.target_proposal_id not in scoped_set
            }
        )

        ancestor_proposals: list[Proposal] = []
        if ancestor_ids:
            ancestor_proposals = (
                db.execute(
                    select(Proposal)
                    .options(joinedload(Proposal.dna_record))
                    .where(
                        Proposal.tenant_id == workspace.slug,
                        Proposal.id.in_(ancestor_ids),
                    )
                )
                .scalars()
                .all()
            )

        all_proposals = list(scoped_proposals) + list(ancestor_proposals)
        proposals_by_id = {p.id: p for p in all_proposals}
        attributions = hydrate_proposal_attribution(db, list(scoped_proposals))

        nodes: list[GraphProposalNode] = []
        for prop in scoped_proposals:
            uploader_name, team_name, supervisor_name, _ = attributions.get(
                prop.id, (None, None, None, None)
            )
            dna_rec = prop.dna_record
            nodes.append(
                GraphProposalNode(
                    id=prop.id,
                    title=dna_rec.title if dna_rec else prop.original_filename,
                    domain=(dna_rec.domain if dna_rec and dna_rec.domain else "General"),
                    team_id=prop.team_id,
                    team_name=team_name,
                    uploaded_by_name=uploader_name,
                    supervisor_name=supervisor_name,
                    tech_stack=_extract_tech_stack(dna_rec),
                    is_ancestor_only=False,
                    created_at=prop.created_at,
                )
            )

        # Ancestor-only nodes: expose non-sensitive archive metadata only
        # (omit uploader, supervisor, and team identifiers).
        for prop in ancestor_proposals:
            dna_rec = prop.dna_record
            nodes.append(
                GraphProposalNode(
                    id=prop.id,
                    title=dna_rec.title if dna_rec else prop.original_filename,
                    domain=(dna_rec.domain if dna_rec and dna_rec.domain else "General"),
                    team_id=None,
                    team_name=None,
                    uploaded_by_name=None,
                    supervisor_name=None,
                    tech_stack=_extract_tech_stack(dna_rec),
                    is_ancestor_only=True,
                    created_at=prop.created_at,
                )
            )

        decider_ids = {m.decided_by_user_id for m in lineage_matches if m.decided_by_user_id}
        deciders = (
            {
                u.id: u.full_name
                for u in db.execute(select(User).where(User.id.in_(decider_ids))).scalars().all()
            }
            if decider_ids
            else {}
        )

        edges: list[GraphLineageEdge] = []
        for m in sorted(lineage_matches, key=lambda row: -row.composite_score):
            src = proposals_by_id.get(m.source_proposal_id)
            tgt = proposals_by_id.get(m.target_proposal_id)
            if src is None or tgt is None:
                continue
            edges.append(
                GraphLineageEdge(
                    id=m.id,
                    source_proposal_id=src.id,
                    source_title=src.dna_record.title if src.dna_record else src.original_filename,
                    target_proposal_id=tgt.id,
                    target_title=tgt.dna_record.title if tgt.dna_record else tgt.original_filename,
                    relationship=":EVOLVED_FROM",
                    composite_score=round(max(0.0, min(1.0, float(m.composite_score))), 4),
                    shared_stack=_shared_stack(
                        _extract_tech_stack(src.dna_record),
                        _extract_tech_stack(tgt.dna_record),
                    ),
                    verdict_note=m.verdict_note,
                    decided_by_name=deciders.get(m.decided_by_user_id or ""),
                    decided_at=m.decided_at,
                )
            )

        counts, domains = _build_counts_and_domains(nodes, edges)
        return GraphLineageResponse(
            workspace_id=workspace.id,
            graph_source="postgres_fallback",
            neo4j_enabled=neo4j_enabled,
            neo4j_status=neo4j_status,  # type: ignore[arg-type]
            status_message=status_message,
            counts=counts,
            nodes=nodes,
            edges=edges,
            domains=domains,
        )

    @staticmethod
    def get_scoped_lineage_graph(
        db: Session,
        *,
        ctx: WorkspaceContext,
        settings: Settings,
    ) -> GraphLineageResponse:
        """Return role/team-scoped lineage graph from Neo4j or PostgreSQL fallback."""
        from app.services.ingestion import (
            ProposalIngestionService,
            resolve_proposal_read_scope,
        )

        team_ids, legacy_owner_id = resolve_proposal_read_scope(db, ctx)
        is_tenant_wide = team_ids is None and legacy_owner_id is None

        filters = ProposalIngestionService._build_scope_filters(
            ctx.workspace.slug,
            team_ids=team_ids,
            legacy_owner_id=legacy_owner_id,
            status=ProposalStatus.DNA_EXTRACTED,
        )
        scoped_proposals = (
            db.execute(
                select(Proposal)
                .options(joinedload(Proposal.dna_record))
                .where(*filters)
                .order_by(Proposal.created_at.desc())
            )
            .scalars()
            .all()
        )
        scoped_ids = [p.id for p in scoped_proposals]

        if not settings.NEO4J_ENABLED:
            return GraphService._project_from_postgres(
                db,
                workspace=ctx.workspace,
                scoped_proposals=scoped_proposals,
                is_tenant_wide=is_tenant_wide,
                neo4j_enabled=False,
                neo4j_status="disabled",
                status_message=(
                    "Neo4j sync is disabled (NEO4J_ENABLED=false); "
                    "showing live PostgreSQL lineage projection."
                ),
            )

        try:
            with get_neo4j_client(settings) as client:
                node_rows, edge_rows = client.query_scoped_lineage(
                    workspace_id=ctx.workspace.id,
                    scoped_proposal_ids=None if is_tenant_wide else scoped_ids,
                )

            nodes: list[GraphProposalNode] = []
            for row in node_rows:
                is_ancestor = bool(row.get("is_ancestor_only", False))
                tech_raw = row.get("tech_stack") or []
                nodes.append(
                    GraphProposalNode(
                        id=str(row["id"]),
                        title=str(row.get("title") or row["id"]),
                        domain=str(row.get("domain") or "General"),
                        # Omit sensitive team/uploader/supervisor fields on ancestor-only nodes
                        team_id=None if is_ancestor else row.get("team_id"),
                        team_name=None if is_ancestor else row.get("team_name"),
                        uploaded_by_name=None if is_ancestor else row.get("uploaded_by_name"),
                        supervisor_name=None if is_ancestor else row.get("supervisor_name"),
                        tech_stack=[str(t) for t in tech_raw if str(t).strip()],
                        is_ancestor_only=is_ancestor,
                        created_at=_parse_iso_dt(row.get("created_at")),
                    )
                )

            edges: list[GraphLineageEdge] = []
            for row in edge_rows:
                edges.append(
                    GraphLineageEdge(
                        id=str(row["id"]),
                        source_proposal_id=str(row["source_proposal_id"]),
                        source_title=str(row.get("source_title") or row["source_proposal_id"]),
                        target_proposal_id=str(row["target_proposal_id"]),
                        target_title=str(row.get("target_title") or row["target_proposal_id"]),
                        relationship=":EVOLVED_FROM",
                        composite_score=round(
                            max(0.0, min(1.0, float(row.get("composite_score") or 0.0))), 4
                        ),
                        shared_stack=[
                            str(t) for t in (row.get("shared_stack") or []) if str(t).strip()
                        ],
                        verdict_note=row.get("verdict_note"),
                        decided_by_name=row.get("decided_by_name"),
                        decided_at=_parse_iso_dt(row.get("decided_at")),
                    )
                )
            edges.sort(key=lambda e: -e.composite_score)

            counts, domains = _build_counts_and_domains(nodes, edges)
            return GraphLineageResponse(
                workspace_id=ctx.workspace.id,
                graph_source="neo4j",
                neo4j_enabled=True,
                neo4j_status="connected",
                status_message=None,
                counts=counts,
                nodes=nodes,
                edges=edges,
                domains=domains,
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Neo4j read failed for workspace %s, falling back to PostgreSQL: %s",
                ctx.workspace.id,
                exc,
            )
            return GraphService._project_from_postgres(
                db,
                workspace=ctx.workspace,
                scoped_proposals=scoped_proposals,
                is_tenant_wide=is_tenant_wide,
                neo4j_enabled=True,
                neo4j_status="unavailable",
                status_message=(
                    "Neo4j is temporarily unreachable; "
                    "showing live PostgreSQL lineage fallback."
                ),
            )
