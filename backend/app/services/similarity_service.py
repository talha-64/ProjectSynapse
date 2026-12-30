from __future__ import annotations

import re
import threading
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.audit import AuditEvent
from app.models.auth import User, Workspace
from app.models.proposal import Proposal, ProposalDNARecord
from app.models.similarity import (
    CalibrationConfig,
    ProposalEmbedding,
    SimilarityMatch,
    SimilarityRun,
)
from app.models.team import Team
from app.schemas.proposal import ProposalStatus
from app.schemas.proposal_dna import ProposalDNA
from app.schemas.similarity import (
    CalibrationApplyResponse,
    CalibrationConfigResponse,
    CalibrationWeights,
    SimilarityAssessment,
    SimilarityMatchResponse,
    SimilarityReportResponse,
    SnippetComparison,
)
from app.services.embedding_service import EmbeddingService, cosine_similarity
from app.services.graph_service import GraphService

_RUN_LOCKS_GUARD = threading.Lock()
_PROPOSAL_RUN_LOCKS: dict[str, threading.RLock] = defaultdict(threading.RLock)

_MAX_BATCH_REPLAY_PROPOSALS = 200
_WORD_RE = re.compile(r"[a-zA-Z0-9+#._-]{3,}")
_PHRASE_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "into",
        "using",
        "used",
        "are",
        "was",
        "were",
        "will",
        "can",
        "their",
        "they",
        "have",
        "has",
        "had",
        "our",
        "your",
        "its",
        "not",
        "but",
        "all",
        "any",
        "also",
        "more",
        "than",
        "such",
        "each",
        "across",
        "through",
        "based",
        "which",
        "when",
        "where",
        "while",
        "between",
        "about",
        "under",
        "over",
        "only",
    }
)


def _get_proposal_lock(proposal_id: str) -> threading.RLock:
    with _RUN_LOCKS_GUARD:
        return _PROPOSAL_RUN_LOCKS[proposal_id]


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _jaccard_similarity(items_a: list[str], items_b: list[str]) -> float:
    set_a = {item.strip().lower() for item in items_a if item and item.strip()}
    set_b = {item.strip().lower() for item in items_b if item and item.strip()}
    if not set_a or not set_b:
        return 0.0
    union = set_a | set_b
    if not union:
        return 0.0
    return len(set_a & set_b) / len(union)


def _truncate_excerpt(text: str, limit: int = 260) -> str:
    clean = " ".join((text or "").split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def _extract_shared_phrases(
    source_text: str, target_text: str, max_phrases: int = 6
) -> list[str]:
    """Extract concise overlapping 2-word phrases and salient domain terms."""
    src_tokens = [
        t.lower()
        for t in _WORD_RE.findall(source_text or "")
        if t.lower() not in _PHRASE_STOPWORDS
    ]
    tgt_tokens = [
        t.lower()
        for t in _WORD_RE.findall(target_text or "")
        if t.lower() not in _PHRASE_STOPWORDS
    ]
    if not src_tokens or not tgt_tokens:
        return []

    src_bigrams = {f"{src_tokens[i]} {src_tokens[i + 1]}" for i in range(len(src_tokens) - 1)}
    tgt_bigrams = {f"{tgt_tokens[i]} {tgt_tokens[i + 1]}" for i in range(len(tgt_tokens) - 1)}
    shared_bigrams = sorted(src_bigrams & tgt_bigrams)

    phrases: list[str] = list(shared_bigrams[:max_phrases])
    if len(phrases) < max_phrases:
        used_words = {w for p in phrases for w in p.split()}
        shared_terms = sorted(
            (set(src_tokens) & set(tgt_tokens)) - used_words,
            key=lambda w: (-len(w), w),
        )
        for term in shared_terms:
            if len(phrases) >= max_phrases:
                break
            if len(term) >= 4:
                phrases.append(term)
    return phrases


def _build_snippets(source_dna: ProposalDNA, target_dna: ProposalDNA) -> dict[str, Any]:
    combined_source = f"{source_dna.problem_statement} {source_dna.proposed_solution}"
    combined_target = f"{target_dna.problem_statement} {target_dna.proposed_solution}"
    shared = _extract_shared_phrases(combined_source, combined_target)
    return {
        "source_problem_excerpt": _truncate_excerpt(source_dna.problem_statement),
        "target_problem_excerpt": _truncate_excerpt(target_dna.problem_statement),
        "source_solution_excerpt": _truncate_excerpt(source_dna.proposed_solution),
        "target_solution_excerpt": _truncate_excerpt(target_dna.proposed_solution),
        "shared_phrases": shared,
    }


def _compute_composite(
    *,
    semantic: float,
    problem: float,
    architecture: float,
    tech_stack: float,
    graph_lineage: float,
    weights: CalibrationWeights,
) -> float:
    denom = (
        weights.semantic
        + weights.problem
        + weights.architecture
        + weights.tech_stack
        + weights.graph_lineage
    )
    if denom <= 1e-9:
        return 0.0
    raw = (
        semantic * weights.semantic
        + problem * weights.problem
        + architecture * weights.architecture
        + tech_stack * weights.tech_stack
        + graph_lineage * weights.graph_lineage
    ) / denom
    return round(max(0.0, min(1.0, raw)), 4)


def _auto_assessment(composite_score: float) -> str:
    if composite_score >= 0.45:
        return SimilarityAssessment.OVERLAP_FLAG.value
    if composite_score >= 0.25:
        return SimilarityAssessment.EVOLVED_LINEAGE.value
    return SimilarityAssessment.DISTINCT.value


def _extract_code_and_cohort(
    proposal: Proposal, dna_rec: ProposalDNARecord | None, team_cohort: str | None
) -> tuple[str, str]:
    filename = proposal.original_filename or ""
    code_match = re.search(r"(FYP-\d{4}-\d{3}|SYN-\d{4}-\d{3})", filename, re.IGNORECASE)
    if code_match:
        code = code_match.group(1).upper()
    else:
        year = proposal.created_at.year if proposal.created_at else 2026
        code = f"FYP-{year}-{proposal.id[:4].upper()}"

    if team_cohort:
        cohort = team_cohort
    else:
        year_match = re.search(r"20\d{2}", code)
        cohort = year_match.group(0) if year_match else str(proposal.created_at.year)
    return code, cohort


class SimilarityService:
    """Multi-factor pgvector HNSW similarity computation and workspace calibration."""

    @staticmethod
    def get_or_create_calibration(db: Session, workspace_id: str) -> CalibrationConfig:
        cfg = db.execute(
            select(CalibrationConfig).where(
                CalibrationConfig.workspace_id == workspace_id
            )
        ).scalar_one_or_none()
        if cfg is None:
            cfg = CalibrationConfig(
                workspace_id=workspace_id,
                active_semantic_weight=0.40,
                active_problem_weight=0.30,
                active_architecture_weight=0.30,
                active_tech_stack_weight=0.0,
                active_graph_lineage_weight=0.0,
                draft_semantic_weight=0.40,
                draft_problem_weight=0.30,
                draft_architecture_weight=0.30,
                draft_tech_stack_weight=0.0,
                draft_graph_lineage_weight=0.0,
                version=1,
                replay_pending=False,
            )
            db.add(cfg)
            db.flush()
        return cfg

    @staticmethod
    def _active_weights(cfg: CalibrationConfig) -> CalibrationWeights:
        return CalibrationWeights(
            semantic=cfg.active_semantic_weight,
            problem=cfg.active_problem_weight,
            architecture=cfg.active_architecture_weight,
            tech_stack=cfg.active_tech_stack_weight,
            graph_lineage=cfg.active_graph_lineage_weight,
        )

    @staticmethod
    def _draft_weights(cfg: CalibrationConfig) -> CalibrationWeights:
        return CalibrationWeights(
            semantic=cfg.draft_semantic_weight,
            problem=cfg.draft_problem_weight,
            architecture=cfg.draft_architecture_weight,
            tech_stack=cfg.draft_tech_stack_weight,
            graph_lineage=cfg.draft_graph_lineage_weight,
        )

    @staticmethod
    def _estimate_flagged_counts(
        db: Session, workspace_id: str, draft_weights: CalibrationWeights
    ) -> tuple[int, int]:
        """Count currently flagged matches and estimate count under draft weights."""
        latest_run_subq = (
            select(
                SimilarityRun.source_proposal_id,
                func.max(SimilarityRun.created_at).label("max_created"),
            )
            .where(SimilarityRun.workspace_id == workspace_id)
            .group_by(SimilarityRun.source_proposal_id)
            .subquery()
        )
        latest_run_ids = (
            db.execute(
                select(SimilarityRun.id).join(
                    latest_run_subq,
                    (SimilarityRun.source_proposal_id == latest_run_subq.c.source_proposal_id)
                    & (SimilarityRun.created_at == latest_run_subq.c.max_created),
                )
            )
            .scalars()
            .all()
        )
        if not latest_run_ids:
            return 0, 0

        matches = (
            db.execute(
                select(SimilarityMatch).where(
                    SimilarityMatch.run_id.in_(latest_run_ids)
                )
            )
            .scalars()
            .all()
        )
        current_flagged = sum(
            1
            for m in matches
            if m.assessment
            in (
                SimilarityAssessment.OVERLAP_FLAG.value,
                SimilarityAssessment.DUPLICATE_OVERLAP.value,
            )
            or m.composite_score >= 0.45
        )
        draft_flagged = 0
        for m in matches:
            recomputed = _compute_composite(
                semantic=m.semantic_score,
                problem=m.problem_score,
                architecture=m.architecture_score,
                tech_stack=m.tech_stack_score,
                graph_lineage=m.graph_lineage_score,
                weights=draft_weights,
            )
            if recomputed >= 0.45 or m.assessment == SimilarityAssessment.DUPLICATE_OVERLAP.value:
                draft_flagged += 1
        return current_flagged, draft_flagged

    @staticmethod
    def serialize_calibration(
        db: Session, cfg: CalibrationConfig
    ) -> CalibrationConfigResponse:
        draft_w = SimilarityService._draft_weights(cfg)
        current_flagged, draft_flagged = SimilarityService._estimate_flagged_counts(
            db, cfg.workspace_id, draft_w
        )
        return CalibrationConfigResponse(
            workspace_id=cfg.workspace_id,
            active_weights=SimilarityService._active_weights(cfg),
            draft_weights=draft_w,
            version=cfg.version,
            replay_pending=cfg.replay_pending,
            graph_lineage_locked=True,
            graph_lineage_note="Pending Neo4j (Slice 3)",
            flagged_count_current=current_flagged,
            flagged_count_draft_estimate=draft_flagged,
            updated_at=cfg.updated_at,
        )

    @staticmethod
    def _retrieve_candidates(
        db: Session,
        *,
        workspace_id: str,
        source_proposal_id: str,
        source_full_vec: list[float],
        top_k: int,
    ) -> list[tuple[str, float]]:
        """Retrieve top-K tenant-scoped candidates via pgvector HNSW (PG) or cosine (SQLite)."""
        dialect = db.bind.dialect.name if db.bind is not None else "sqlite"

        if dialect == "postgresql":
            dist_expr = ProposalEmbedding.embedding.cosine_distance(source_full_vec)
            rows = db.execute(
                select(ProposalEmbedding.proposal_id, dist_expr.label("dist"))
                .where(
                    ProposalEmbedding.workspace_id == workspace_id,
                    ProposalEmbedding.section_key == "full",
                    ProposalEmbedding.proposal_id != source_proposal_id,
                )
                .order_by(dist_expr.asc())
                .limit(top_k)
            ).all()
            return [
                (str(pid), max(0.0, min(1.0, 1.0 - float(dist))))
                for pid, dist in rows
            ]

        # Deterministic SQLite cosine fallback matching PG `1 - cosine_distance`
        rows = (
            db.execute(
                select(ProposalEmbedding.proposal_id, ProposalEmbedding.embedding).where(
                    ProposalEmbedding.workspace_id == workspace_id,
                    ProposalEmbedding.section_key == "full",
                    ProposalEmbedding.proposal_id != source_proposal_id,
                )
            )
            .all()
        )
        scored = [
            (str(pid), cosine_similarity(source_full_vec, list(vec)))
            for pid, vec in rows
        ]
        scored.sort(key=lambda item: (-item[1], item[0]))
        return scored[:top_k]

    @staticmethod
    def _load_existing_manual_verdicts(
        db: Session, workspace_id: str, source_proposal_id: str
    ) -> dict[str, tuple[str, str | None, str | None, datetime | None]]:
        """Carry forward latest manual verdicts for (source, target) pairs across replays."""
        rows = (
            db.execute(
                select(SimilarityMatch)
                .where(
                    SimilarityMatch.workspace_id == workspace_id,
                    SimilarityMatch.source_proposal_id == source_proposal_id,
                    SimilarityMatch.decided_by_user_id.is_not(None),
                )
                .order_by(SimilarityMatch.decided_at.desc(), SimilarityMatch.created_at.desc())
            )
            .scalars()
            .all()
        )
        verdicts: dict[str, tuple[str, str | None, str | None, datetime | None]] = {}
        for row in rows:
            if row.target_proposal_id not in verdicts:
                verdicts[row.target_proposal_id] = (
                    row.assessment,
                    row.verdict_note,
                    row.decided_by_user_id,
                    row.decided_at,
                )
        return verdicts

    @staticmethod
    def run_similarity_for_proposal(
        db: Session,
        *,
        workspace: Workspace,
        proposal: Proposal,
        settings: Settings,
        ensure_embeddings: bool = True,
    ) -> SimilarityRun:
        """Compute and persist a multi-factor similarity run for one proposal."""
        lock = _get_proposal_lock(proposal.id)
        with lock:
            dna_rec = db.execute(
                select(ProposalDNARecord).where(
                    ProposalDNARecord.proposal_id == proposal.id
                )
            ).scalar_one_or_none()
            if dna_rec is None:
                raise ValueError("Proposal does not have extracted Proposal DNA yet.")

            source_dna = ProposalDNA.model_validate(dna_rec.dna_payload)
            source_embs = {
                row.section_key: list(row.embedding)
                for row in db.execute(
                    select(ProposalEmbedding).where(
                        ProposalEmbedding.proposal_id == proposal.id
                    )
                )
                .scalars()
                .all()
            }
            if "full" not in source_embs:
                if not ensure_embeddings:
                    raise ValueError("Proposal embeddings are not generated yet.")
                EmbeddingService.embed_proposal(
                    db,
                    workspace_id=workspace.id,
                    proposal_id=proposal.id,
                    dna=source_dna,
                    settings=settings,
                )
                source_embs = {
                    row.section_key: list(row.embedding)
                    for row in db.execute(
                        select(ProposalEmbedding).where(
                            ProposalEmbedding.proposal_id == proposal.id
                        )
                    )
                    .scalars()
                    .all()
                }

            cfg = SimilarityService.get_or_create_calibration(db, workspace.id)
            weights = SimilarityService._active_weights(cfg)
            candidates = SimilarityService._retrieve_candidates(
                db,
                workspace_id=workspace.id,
                source_proposal_id=proposal.id,
                source_full_vec=source_embs["full"],
                top_k=settings.SIMILARITY_TOP_K,
            )

            candidate_ids = [cid for cid, _ in candidates]
            candidate_section_embs: dict[str, dict[str, list[float]]] = defaultdict(dict)
            candidate_dnas: dict[str, ProposalDNA] = {}

            if candidate_ids:
                # Batch load all candidate section embeddings in 1 query
                emb_rows = (
                    db.execute(
                        select(ProposalEmbedding).where(
                            ProposalEmbedding.workspace_id == workspace.id,
                            ProposalEmbedding.proposal_id.in_(candidate_ids),
                        )
                    )
                    .scalars()
                    .all()
                )
                for emb in emb_rows:
                    candidate_section_embs[emb.proposal_id][emb.section_key] = list(
                        emb.embedding
                    )

                # Batch load all candidate DNA records in 1 query
                dna_rows = (
                    db.execute(
                        select(ProposalDNARecord).where(
                            ProposalDNARecord.proposal_id.in_(candidate_ids)
                        )
                    )
                    .scalars()
                    .all()
                )
                for rec in dna_rows:
                    candidate_dnas[rec.proposal_id] = ProposalDNA.model_validate(
                        rec.dna_payload
                    )

            prior_verdicts = SimilarityService._load_existing_manual_verdicts(
                db, workspace.id, proposal.id
            )
            min_threshold = workspace.min_similarity_score_pct / 100.0

            computed_matches: list[dict[str, Any]] = []
            for target_id, semantic_score in candidates:
                target_dna = candidate_dnas.get(target_id)
                if target_dna is None:
                    continue
                t_vecs = candidate_section_embs.get(target_id, {})

                prob_sim = cosine_similarity(
                    source_embs.get("problem_statement", []),
                    t_vecs.get("problem_statement", []),
                )
                sol_sim = cosine_similarity(
                    source_embs.get("proposed_solution", []),
                    t_vecs.get("proposed_solution", []),
                )
                problem_score = round((prob_sim + sol_sim) / 2.0, 4)

                arch_score = round(
                    cosine_similarity(
                        source_embs.get("architecture_summary", []),
                        t_vecs.get("architecture_summary", []),
                    ),
                    4,
                )
                tech_score = round(
                    _jaccard_similarity(source_dna.tech_stack, target_dna.tech_stack),
                    4,
                )
                graph_score = 0.0  # Pending Neo4j (Slice 3)

                composite = _compute_composite(
                    semantic=semantic_score,
                    problem=problem_score,
                    architecture=arch_score,
                    tech_stack=tech_score,
                    graph_lineage=graph_score,
                    weights=weights,
                )

                manual = prior_verdicts.get(target_id)
                if composite < min_threshold and manual is None:
                    continue

                if manual is not None:
                    assessment, note, decided_by, decided_at = manual
                else:
                    assessment = _auto_assessment(composite)
                    note = None
                    decided_by = None
                    decided_at = None

                computed_matches.append(
                    {
                        "target_proposal_id": target_id,
                        "composite_score": composite,
                        "semantic_score": round(semantic_score, 4),
                        "problem_score": problem_score,
                        "architecture_score": arch_score,
                        "tech_stack_score": tech_score,
                        "graph_lineage_score": graph_score,
                        "shared_phrases_json": _build_snippets(source_dna, target_dna),
                        "assessment": assessment,
                        "verdict_note": note,
                        "decided_by_user_id": decided_by,
                        "decided_at": decided_at,
                    }
                )

            computed_matches.sort(key=lambda m: -m["composite_score"])

            max_composite = (
                computed_matches[0]["composite_score"] if computed_matches else 0.0
            )
            max_semantic = max(
                (m["semantic_score"] for m in computed_matches), default=0.0
            )
            max_arch_stack = max(
                (
                    max(m["architecture_score"], m["tech_stack_score"])
                    for m in computed_matches
                ),
                default=0.0,
            )

            run = SimilarityRun(
                workspace_id=workspace.id,
                source_proposal_id=proposal.id,
                calibration_version=cfg.version,
                overall_novelty_score=round(max(0.0, (1.0 - max_composite) * 100.0), 1),
                max_archive_overlap=round(max_composite * 100.0, 1),
                max_semantic_score=round(max_semantic, 2),
                max_arch_stack_overlap=round(max_arch_stack * 100.0, 1),
                candidate_count=len(candidates),
                is_stale=False,
            )
            db.add(run)
            db.flush()

            for item in computed_matches:
                db.add(
                    SimilarityMatch(
                        run_id=run.id,
                        workspace_id=workspace.id,
                        source_proposal_id=proposal.id,
                        calibration_version=cfg.version,
                        **item,
                    )
                )
            db.flush()
            return run

    @staticmethod
    def refresh_affected_proposals_for_new_submission(
        db: Session,
        *,
        workspace: Workspace,
        new_proposal: Proposal,
        settings: Settings,
    ) -> int:
        """Incrementally refresh top-K affected existing proposals in the same workspace.

        Bounded by `settings.SIMILARITY_AUTO_REFRESH_LIMIT`, strictly tenant-scoped,
        protected by per-proposal RLocks inside `run_similarity_for_proposal`, and
        preserves all existing manual evaluator verdicts.
        """
        limit = settings.SIMILARITY_AUTO_REFRESH_LIMIT
        if limit <= 0:
            return 0

        new_full_emb = db.execute(
            select(ProposalEmbedding.embedding).where(
                ProposalEmbedding.workspace_id == workspace.id,
                ProposalEmbedding.proposal_id == new_proposal.id,
                ProposalEmbedding.section_key == "full",
            )
        ).scalar_one_or_none()
        if new_full_emb is None:
            return 0

        # 1) Top-K pgvector/cosine neighbors in the same workspace
        neighbor_candidates = SimilarityService._retrieve_candidates(
            db,
            workspace_id=workspace.id,
            source_proposal_id=new_proposal.id,
            source_full_vec=list(new_full_emb),
            top_k=limit,
        )
        ordered_ids: list[str] = []
        seen: set[str] = {new_proposal.id}
        for candidate_id, _ in neighbor_candidates:
            if candidate_id not in seen:
                seen.add(candidate_id)
                ordered_ids.append(candidate_id)

        # 2) Any existing matches in this workspace that already reference new_proposal
        if len(ordered_ids) < limit:
            existing_ref_ids = (
                db.execute(
                    select(SimilarityMatch.source_proposal_id)
                    .where(
                        SimilarityMatch.workspace_id == workspace.id,
                        SimilarityMatch.target_proposal_id == new_proposal.id,
                    )
                    .distinct()
                    .limit(limit)
                )
                .scalars()
                .all()
            )
            for ref_id in existing_ref_ids:
                if ref_id not in seen and len(ordered_ids) < limit:
                    seen.add(ref_id)
                    ordered_ids.append(ref_id)

        if not ordered_ids:
            return 0

        affected_rows = (
            db.execute(
                select(Proposal).where(
                    Proposal.id.in_(ordered_ids),
                    Proposal.tenant_id == workspace.slug,
                    Proposal.status == ProposalStatus.DNA_EXTRACTED,
                )
            )
            .scalars()
            .all()
        )
        affected_by_id = {p.id: p for p in affected_rows}

        refreshed = 0
        for pid in ordered_ids:
            target_prop = affected_by_id.get(pid)
            if target_prop is None:
                continue
            try:
                with db.begin_nested():
                    SimilarityService.run_similarity_for_proposal(
                        db,
                        workspace=workspace,
                        proposal=target_prop,
                        settings=settings,
                        ensure_embeddings=False,
                    )
                refreshed += 1
            except Exception:  # noqa: BLE001
                continue
        return refreshed

    @staticmethod
    def get_latest_report(
        db: Session,
        *,
        workspace: Workspace,
        proposal: Proposal,
        settings: Settings,
        auto_compute: bool = True,
    ) -> SimilarityReportResponse:
        dna_rec = db.execute(
            select(ProposalDNARecord).where(
                ProposalDNARecord.proposal_id == proposal.id
            )
        ).scalar_one_or_none()
        proposal_title = dna_rec.title if dna_rec else proposal.original_filename
        proposal_domain = dna_rec.domain if dna_rec else "General"

        # Hydrate uploader/team/supervisor attribution for shared visibility
        uploader_name: str | None = None
        team_name: str | None = None
        supervisor_name: str | None = None
        team_obj = (
            db.execute(select(Team).where(Team.id == proposal.team_id)).scalar_one_or_none()
            if proposal.team_id
            else None
        )
        if team_obj is not None:
            team_name = team_obj.team_name
        sup_uid = team_obj.supervisor_user_id if team_obj else None
        lookup_user_ids = {uid for uid in (proposal.uploaded_by, sup_uid) if uid}
        if lookup_user_ids:
            u_map = {
                u.id: u.full_name
                for u in db.execute(select(User).where(User.id.in_(lookup_user_ids)))
                .scalars()
                .all()
            }
            uploader_name = u_map.get(proposal.uploaded_by)
            if team_obj and team_obj.supervisor_user_id:
                supervisor_name = u_map.get(team_obj.supervisor_user_id)

        run = db.execute(
            select(SimilarityRun)
            .where(
                SimilarityRun.workspace_id == workspace.id,
                SimilarityRun.source_proposal_id == proposal.id,
            )
            .order_by(SimilarityRun.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()

        if run is None and auto_compute and dna_rec is not None:
            lock = _get_proposal_lock(proposal.id)
            with lock:
                run = db.execute(
                    select(SimilarityRun)
                    .where(
                        SimilarityRun.workspace_id == workspace.id,
                        SimilarityRun.source_proposal_id == proposal.id,
                    )
                    .order_by(SimilarityRun.created_at.desc())
                    .limit(1)
                ).scalar_one_or_none()
                if run is None:
                    run = SimilarityService.run_similarity_for_proposal(
                        db,
                        workspace=workspace,
                        proposal=proposal,
                        settings=settings,
                    )
                    db.commit()

        if run is None:
            return SimilarityReportResponse(
                proposal_id=proposal.id,
                proposal_title=proposal_title,
                proposal_domain=proposal_domain,
                uploaded_by_name=uploader_name,
                team_id=proposal.team_id,
                team_name=team_name,
                supervisor_name=supervisor_name,
                status="pending",
                min_similarity_score_pct=workspace.min_similarity_score_pct,
            )

        run_count = int(
            db.execute(
                select(func.count(SimilarityRun.id)).where(
                    SimilarityRun.workspace_id == workspace.id,
                    SimilarityRun.source_proposal_id == proposal.id,
                )
            ).scalar_one()
        )

        match_rows = (
            db.execute(
                select(SimilarityMatch)
                .where(SimilarityMatch.run_id == run.id)
                .order_by(SimilarityMatch.composite_score.desc())
            )
            .scalars()
            .all()
        )
        return SimilarityService._serialize_report(
            db,
            workspace=workspace,
            proposal_id=proposal.id,
            proposal_title=proposal_title,
            proposal_domain=proposal_domain,
            uploaded_by_name=uploader_name,
            team_id=proposal.team_id,
            team_name=team_name,
            supervisor_name=supervisor_name,
            source_created_at=proposal.created_at,
            run_count=run_count,
            run=run,
            match_rows=match_rows,
        )

    @staticmethod
    def _serialize_report(
        db: Session,
        *,
        workspace: Workspace,
        proposal_id: str,
        proposal_title: str,
        proposal_domain: str,
        uploaded_by_name: str | None = None,
        team_id: str | None = None,
        team_name: str | None = None,
        supervisor_name: str | None = None,
        source_created_at: datetime | None = None,
        run_count: int = 1,
        run: SimilarityRun,
        match_rows: list[SimilarityMatch],
    ) -> SimilarityReportResponse:
        target_ids = [m.target_proposal_id for m in match_rows]
        decider_ids = [m.decided_by_user_id for m in match_rows if m.decided_by_user_id]

        target_proposals: dict[str, Proposal] = {}
        target_dnas: dict[str, ProposalDNARecord] = {}
        team_cohorts: dict[str, str] = {}
        decider_names: dict[str, str] = {}

        if target_ids:
            for p in (
                db.execute(select(Proposal).where(Proposal.id.in_(target_ids)))
                .scalars()
                .all()
            ):
                target_proposals[p.id] = p
            for d in (
                db.execute(
                    select(ProposalDNARecord).where(
                        ProposalDNARecord.proposal_id.in_(target_ids)
                    )
                )
                .scalars()
                .all()
            ):
                target_dnas[d.proposal_id] = d
            team_ids = [p.team_id for p in target_proposals.values() if p.team_id]
            if team_ids:
                for t in (
                    db.execute(select(Team).where(Team.id.in_(team_ids)))
                    .scalars()
                    .all()
                ):
                    team_cohorts[t.id] = t.cohort

        if decider_ids:
            for u in (
                db.execute(select(User).where(User.id.in_(decider_ids)))
                .scalars()
                .all()
            ):
                decider_names[u.id] = u.full_name

        serialized_matches: list[SimilarityMatchResponse] = []
        for m in match_rows:
            t_prop = target_proposals.get(m.target_proposal_id)
            t_dna = target_dnas.get(m.target_proposal_id)
            if t_prop is None:
                continue
            code, cohort = _extract_code_and_cohort(
                t_prop, t_dna, team_cohorts.get(t_prop.team_id or "")
            )
            serialized_matches.append(
                SimilarityMatchResponse(
                    id=m.id,
                    run_id=m.run_id,
                    source_proposal_id=m.source_proposal_id,
                    target_proposal_id=m.target_proposal_id,
                    target_title=t_dna.title if t_dna else t_prop.original_filename,
                    target_domain=t_dna.domain if t_dna else "General",
                    target_cohort=cohort,
                    target_code=code,
                    composite_score=m.composite_score,
                    semantic_score=m.semantic_score,
                    problem_score=m.problem_score,
                    architecture_score=m.architecture_score,
                    tech_stack_score=m.tech_stack_score,
                    graph_lineage_score=m.graph_lineage_score,
                    assessment=SimilarityAssessment(m.assessment),
                    verdict_note=m.verdict_note,
                    decided_by_user_id=m.decided_by_user_id,
                    decided_by_name=decider_names.get(m.decided_by_user_id or ""),
                    decided_at=m.decided_at,
                    calibration_version=m.calibration_version,
                    snippets=SnippetComparison.model_validate(
                        m.shared_phrases_json or {}
                    ),
                )
            )

        has_newer_target = bool(
            source_created_at is not None
            and any(
                tp.created_at is not None
                and _as_utc(tp.created_at) > _as_utc(source_created_at)
                for tp in target_proposals.values()
            )
        )
        auto_refreshed = run_count > 1 or has_newer_target

        return SimilarityReportResponse(
            proposal_id=proposal_id,
            proposal_title=proposal_title,
            proposal_domain=proposal_domain,
            uploaded_by_name=uploaded_by_name,
            team_id=team_id,
            team_name=team_name,
            supervisor_name=supervisor_name,
            status="completed",
            run_id=run.id,
            calibration_version=run.calibration_version,
            min_similarity_score_pct=workspace.min_similarity_score_pct,
            overall_novelty_score=run.overall_novelty_score,
            max_archive_overlap=run.max_archive_overlap,
            max_semantic_score=run.max_semantic_score,
            max_arch_stack_overlap=run.max_arch_stack_overlap,
            candidate_count=run.candidate_count,
            is_stale=run.is_stale,
            created_at=run.created_at,
            updated_at=run.created_at,
            auto_refreshed=auto_refreshed,
            matches=serialized_matches,
        )

    @staticmethod
    def update_match_verdict(
        db: Session,
        *,
        workspace: Workspace,
        match_id: str,
        actor: User,
        assessment: str,
        verdict_note: str | None,
        settings: Settings | None = None,
    ) -> SimilarityMatchResponse | None:
        match = db.execute(
            select(SimilarityMatch).where(
                SimilarityMatch.id == match_id,
                SimilarityMatch.workspace_id == workspace.id,
            )
        ).scalar_one_or_none()
        if match is None:
            return None

        prior_assessment = match.assessment
        match.assessment = assessment
        match.verdict_note = (verdict_note or "").strip() or None
        match.decided_by_user_id = actor.id
        match.decided_at = _utcnow()

        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="similarity.verdict_updated",
                target_type="similarity_match",
                target_id=match.id,
                metadata_json={
                    "source_proposal_id": match.source_proposal_id,
                    "target_proposal_id": match.target_proposal_id,
                    "previous_assessment": prior_assessment,
                    "new_assessment": assessment,
                    "verdict_note": match.verdict_note,
                },
            )
        )
        db.commit()
        db.refresh(match)

        # Non-fatal Neo4j :EVOLVED_FROM upsert/delete
        if settings is not None:
            GraphService.sync_verdict_lineage_nonfatal(
                db,
                workspace_id=workspace.id,
                match=match,
                decided_by_name=actor.full_name,
                settings=settings,
            )

        t_prop = db.execute(
            select(Proposal).where(Proposal.id == match.target_proposal_id)
        ).scalar_one()
        t_dna = db.execute(
            select(ProposalDNARecord).where(
                ProposalDNARecord.proposal_id == match.target_proposal_id
            )
        ).scalar_one_or_none()
        team_cohort = None
        if t_prop.team_id:
            team = db.execute(select(Team).where(Team.id == t_prop.team_id)).scalar_one_or_none()
            team_cohort = team.cohort if team else None
        code, cohort = _extract_code_and_cohort(t_prop, t_dna, team_cohort)

        return SimilarityMatchResponse(
            id=match.id,
            run_id=match.run_id,
            source_proposal_id=match.source_proposal_id,
            target_proposal_id=match.target_proposal_id,
            target_title=t_dna.title if t_dna else t_prop.original_filename,
            target_domain=t_dna.domain if t_dna else "General",
            target_cohort=cohort,
            target_code=code,
            composite_score=match.composite_score,
            semantic_score=match.semantic_score,
            problem_score=match.problem_score,
            architecture_score=match.architecture_score,
            tech_stack_score=match.tech_stack_score,
            graph_lineage_score=match.graph_lineage_score,
            assessment=SimilarityAssessment(match.assessment),
            verdict_note=match.verdict_note,
            decided_by_user_id=match.decided_by_user_id,
            decided_by_name=actor.full_name,
            decided_at=match.decided_at,
            calibration_version=match.calibration_version,
            snippets=SnippetComparison.model_validate(match.shared_phrases_json or {}),
        )

    @staticmethod
    def update_calibration_draft(
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        weights: CalibrationWeights,
    ) -> CalibrationConfigResponse:
        cfg = SimilarityService.get_or_create_calibration(db, workspace.id)
        cfg.draft_semantic_weight = round(weights.semantic, 4)
        cfg.draft_problem_weight = round(weights.problem, 4)
        cfg.draft_architecture_weight = round(weights.architecture, 4)
        cfg.draft_tech_stack_weight = round(weights.tech_stack, 4)
        cfg.draft_graph_lineage_weight = 0.0
        cfg.replay_pending = True
        cfg.updated_by_user_id = actor.id
        cfg.updated_at = _utcnow()

        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="calibration.draft_updated",
                target_type="calibration_config",
                target_id=cfg.id,
                metadata_json={
                    "draft_weights": weights.model_dump(),
                    "version": cfg.version,
                },
            )
        )
        db.commit()
        db.refresh(cfg)
        return SimilarityService.serialize_calibration(db, cfg)

    @staticmethod
    def apply_calibration_and_replay(
        db: Session,
        *,
        workspace: Workspace,
        actor: User,
        settings: Settings,
    ) -> CalibrationApplyResponse:
        cfg = SimilarityService.get_or_create_calibration(db, workspace.id)
        cfg.active_semantic_weight = cfg.draft_semantic_weight
        cfg.active_problem_weight = cfg.draft_problem_weight
        cfg.active_architecture_weight = cfg.draft_architecture_weight
        cfg.active_tech_stack_weight = cfg.draft_tech_stack_weight
        cfg.active_graph_lineage_weight = 0.0
        cfg.version += 1
        cfg.replay_pending = False
        cfg.updated_by_user_id = actor.id
        cfg.updated_at = _utcnow()
        db.flush()

        # Bounded replay: only DNA_EXTRACTED proposals with existing full embeddings
        embedded_proposal_ids = (
            db.execute(
                select(ProposalEmbedding.proposal_id)
                .where(
                    ProposalEmbedding.workspace_id == workspace.id,
                    ProposalEmbedding.section_key == "full",
                )
                .limit(_MAX_BATCH_REPLAY_PROPOSALS)
            )
            .scalars()
            .all()
        )
        proposals = (
            db.execute(
                select(Proposal)
                .where(
                    Proposal.id.in_(embedded_proposal_ids),
                    Proposal.tenant_id == workspace.slug,
                    Proposal.status == ProposalStatus.DNA_EXTRACTED,
                )
                .order_by(Proposal.created_at.desc())
            )
            .scalars()
            .all()
            if embedded_proposal_ids
            else []
        )

        replayed = 0
        for prop in proposals:
            SimilarityService.run_similarity_for_proposal(
                db,
                workspace=workspace,
                proposal=prop,
                settings=settings,
                ensure_embeddings=False,
            )
            replayed += 1

        db.add(
            AuditEvent(
                workspace_id=workspace.id,
                actor_user_id=actor.id,
                action="calibration.applied",
                target_type="calibration_config",
                target_id=cfg.id,
                metadata_json={
                    "active_weights": SimilarityService._active_weights(cfg).model_dump(),
                    "version": cfg.version,
                    "replayed_proposals": replayed,
                },
            )
        )
        db.commit()
        db.refresh(cfg)

        return CalibrationApplyResponse(
            config=SimilarityService.serialize_calibration(db, cfg),
            replayed_proposals=replayed,
        )
