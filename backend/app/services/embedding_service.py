from __future__ import annotations

import hashlib
import logging
import math
import re
import time
from typing import Any, Protocol

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.proposal import Proposal, ProposalDNARecord
from app.models.similarity import (
    DEFAULT_EMBEDDING_DIM,
    EMBEDDING_SECTIONS,
    ProposalEmbedding,
)
from app.schemas.proposal import ProposalStatus
from app.schemas.proposal_dna import ProposalDNA

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9+#._-]{1,}")
_STOPWORDS = frozenset(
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
        "system",
        "project",
        "application",
    }
)


class EmbeddingProvider(Protocol):
    """Protocol for generating fixed-dimension L2-normalized dense vectors."""

    @property
    def model_name(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


def _normalize_vector(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 1e-12:
        # Return deterministic non-zero unit vector so cosine distance is always defined
        out = [0.0] * len(vec)
        if out:
            out[0] = 1.0
        return out
    return [v / norm for v in vec]


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute clamped [0.0, 1.0] cosine similarity matching pgvector `1 - cosine_distance`."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b, strict=False))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a <= 1e-12 or norm_b <= 1e-12:
        return 0.0
    score = dot / (norm_a * norm_b)
    return max(0.0, min(1.0, float(score)))


class DeterministicLocalEmbedder:
    """Offline, deterministic feature-hashing embedder (384-d unit-normalized).

    Hashes normalized unigrams, bigrams, and character trigrams into signed buckets so
    semantically overlapping proposals produce stable, realistic cosine similarities
    without requiring external API keys.
    """

    def __init__(
        self,
        dimension: int = DEFAULT_EMBEDDING_DIM,
        model_name: str = "synapse-local-hash-v1",
    ) -> None:
        self._dimension = dimension
        self._model_name = model_name

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        return self._dimension

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self._dimension
        tokens = [
            tok
            for tok in _TOKEN_RE.findall((text or "").lower())
            if tok not in _STOPWORDS and len(tok) >= 2
        ]
        if not tokens:
            return _normalize_vector(vec)

        features: list[tuple[str, float]] = []
        for tok in tokens:
            features.append((f"u:{tok}", 1.0))
            if len(tok) >= 4:
                # Character 3-grams and 4-grams capture morphological/domain-stem overlap
                # (e.g. cyber/cybersecurity, detect/detection, respond/response).
                for i in range(len(tok) - 2):
                    features.append((f"c3:{tok[i : i + 3]}", 0.35))
                for i in range(len(tok) - 3):
                    features.append((f"c4:{tok[i : i + 4]}", 0.25))
        for i in range(len(tokens) - 1):
            features.append((f"b:{tokens[i]}_{tokens[i + 1]}", 1.5))

        for feat, weight in features:
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "big") % self._dimension
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign * weight

        return _normalize_vector(vec)

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]


class OpenAICompatibleEmbedder:
    """Optional external embedding provider with automatic fallback to local embedder."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._dimension = settings.EMBEDDING_DIMENSION
        self._model_name = settings.EMBEDDING_MODEL
        self._fallback = DeterministicLocalEmbedder(
            dimension=self._dimension, model_name="synapse-local-hash-v1"
        )

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not self._settings.LLM_API_KEY:
            return self._fallback.embed_texts(texts)

        base_url = (self._settings.LLM_BASE_URL or "https://api.openai.com/v1").rstrip("/")
        try:
            response = httpx.post(
                f"{base_url}/embeddings",
                headers={
                    "Authorization": f"Bearer {self._settings.LLM_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={"model": self._model_name, "input": texts},
                timeout=self._settings.LLM_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
            data = payload.get("data", [])
            vectors: list[list[float]] = []
            for item in data:
                raw = [float(x) for x in item.get("embedding", [])]
                if len(raw) >= self._dimension:
                    raw = raw[: self._dimension]
                else:
                    raw = raw + [0.0] * (self._dimension - len(raw))
                vectors.append(_normalize_vector(raw))
            if len(vectors) == len(texts):
                return vectors
        except Exception:
            pass
        return self._fallback.embed_texts(texts)


class GeminiEmbedder:
    """Optional Gemini embedding provider with non-fatal fallback to local embedder."""

    DEFAULT_MODEL = "gemini-embedding-001"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._dimension = settings.EMBEDDING_DIMENSION
        configured_model = (settings.EMBEDDING_MODEL or "").strip()
        if not configured_model or configured_model == "synapse-local-hash-v1":
            self._model_name = self.DEFAULT_MODEL
        else:
            self._model_name = configured_model
        self._fallback = DeterministicLocalEmbedder(
            dimension=self._dimension, model_name="synapse-local-hash-v1"
        )

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if not self._settings.LLM_API_KEY:
            return self._fallback.embed_texts(texts)

        model_id = self._model_name.removeprefix("models/")
        base_url = (
            self._settings.LLM_BASE_URL
            or "https://generativelanguage.googleapis.com/v1beta"
        ).rstrip("/")
        url = f"{base_url}/models/{model_id}:batchEmbedContents"
        requests_payload = [
            {
                "model": f"models/{model_id}",
                "content": {"parts": [{"text": text}]},
                "outputDimensionality": self._dimension,
            }
            for text in texts
        ]
        try:
            response = httpx.post(
                url,
                headers={
                    "x-goog-api-key": self._settings.LLM_API_KEY,
                    "Content-Type": "application/json",
                },
                json={"requests": requests_payload},
                timeout=self._settings.LLM_TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            payload = response.json()
            embeddings = payload.get("embeddings", [])
            vectors: list[list[float]] = []
            for item in embeddings:
                raw = [float(x) for x in item.get("values", [])]
                if len(raw) >= self._dimension:
                    raw = raw[: self._dimension]
                else:
                    raw = raw + [0.0] * (self._dimension - len(raw))
                vectors.append(_normalize_vector(raw))
            if len(vectors) == len(texts):
                return vectors
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Gemini embedding request failed (%s); falling back to local embedder.",
                type(exc).__name__,
            )
        return self._fallback.embed_texts(texts)


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.EMBEDDING_PROVIDER == "gemini" and settings.LLM_API_KEY:
        return GeminiEmbedder(settings)
    if settings.EMBEDDING_PROVIDER == "openai_compatible" and settings.LLM_API_KEY:
        return OpenAICompatibleEmbedder(settings)
    return DeterministicLocalEmbedder(
        dimension=settings.EMBEDDING_DIMENSION,
        model_name=settings.EMBEDDING_MODEL,
    )


def _clean_text(value: str | None) -> str | None:
    cleaned = " ".join((value or "").split()).strip()
    return cleaned if cleaned else None


def _clean_list_text(items: list[str] | None) -> str | None:
    if not items:
        return None
    parts = [" ".join(str(x).split()).strip() for x in items if str(x).strip()]
    return "; ".join(parts) if parts else None


def extract_section_texts(dna: ProposalDNA | dict[str, Any]) -> dict[str, str | None]:
    """Build canonical section strings from ProposalDNA without silent padding.

    Returns `None` for any missing/empty section so callers never embed or compare
    synthetic fallback vectors.
    """
    parsed = dna if isinstance(dna, ProposalDNA) else ProposalDNA.model_validate(dna)
    problem_text = _clean_text(parsed.problem_statement)
    solution_text = _clean_text(parsed.proposed_solution)
    objectives_text = _clean_list_text(parsed.objectives)
    rq_text = _clean_list_text(parsed.research_questions)
    features_text = _clean_list_text(parsed.key_features)
    arch_text = _clean_text(parsed.architecture_summary)
    datasets_text = _clean_list_text(parsed.datasets_or_inputs)
    tech_text = ", ".join(t.strip() for t in parsed.tech_stack if t and t.strip()) or None

    full_text = " ".join(
        part
        for part in [
            _clean_text(parsed.title),
            _clean_text(parsed.domain),
            problem_text,
            solution_text,
            objectives_text,
            rq_text,
            features_text,
            arch_text,
            tech_text,
            datasets_text,
        ]
        if part
    )
    return {
        "full": full_text or parsed.title,
        "problem_statement": problem_text,
        "proposed_solution": solution_text,
        "objectives": objectives_text,
        "research_questions": rq_text,
        "key_features": features_text,
        "architecture_summary": arch_text,
        "datasets_or_inputs": datasets_text,
    }


class EmbeddingService:
    """Manages idempotent upserts of non-empty section-level proposal embeddings."""

    @staticmethod
    def embed_proposal(
        db: Session,
        *,
        workspace_id: str,
        proposal_id: str,
        dna: ProposalDNA | dict[str, Any],
        settings: Settings,
        provider: EmbeddingProvider | None = None,
    ) -> list[ProposalEmbedding]:
        embedder = provider or build_embedding_provider(settings)
        section_texts = extract_section_texts(dna)
        present_keys = [
            key for key in EMBEDDING_SECTIONS if section_texts.get(key) is not None
        ]
        vectors = (
            embedder.embed_texts([str(section_texts[k]) for k in present_keys])
            if present_keys
            else []
        )

        # Remove stale/now-empty section rows so missing sections never leave fake vectors.
        if present_keys:
            db.execute(
                delete(ProposalEmbedding).where(
                    ProposalEmbedding.proposal_id == proposal_id,
                    ProposalEmbedding.section_key.notin_(present_keys),
                )
            )
        else:
            db.execute(
                delete(ProposalEmbedding).where(
                    ProposalEmbedding.proposal_id == proposal_id
                )
            )

        existing_rows = {
            row.section_key: row
            for row in db.execute(
                select(ProposalEmbedding).where(
                    ProposalEmbedding.proposal_id == proposal_id
                )
            )
            .scalars()
            .all()
        }

        saved: list[ProposalEmbedding] = []
        for section_key, vector in zip(present_keys, vectors, strict=True):
            row = existing_rows.get(section_key)
            if row is None:
                row = ProposalEmbedding(
                    workspace_id=workspace_id,
                    proposal_id=proposal_id,
                    section_key=section_key,
                    embedding=vector,
                    model_name=embedder.model_name,
                )
                db.add(row)
            else:
                row.workspace_id = workspace_id
                row.embedding = vector
                row.model_name = embedder.model_name
            saved.append(row)

        db.flush()
        return saved

    @staticmethod
    def ensure_ten_factor_embeddings(
        db: Session,
        *,
        workspace_id: str,
        proposal_ids: list[str],
        settings: Settings,
        max_backfill: int = 50,
        provider: EmbeddingProvider | None = None,
    ) -> int:
        """Lazily backfill only proposals missing newly added non-empty section keys.

        Strictly bounded by `max_backfill` and skips proposals whose non-empty section
        keys are already present in `proposal_embeddings` to keep replay latency low.
        """
        if not proposal_ids or max_backfill <= 0:
            return 0

        t0 = time.perf_counter()
        existing_keys_by_prop: dict[str, set[str]] = {pid: set() for pid in proposal_ids}
        for pid, skey in db.execute(
            select(ProposalEmbedding.proposal_id, ProposalEmbedding.section_key).where(
                ProposalEmbedding.workspace_id == workspace_id,
                ProposalEmbedding.proposal_id.in_(proposal_ids),
            )
        ).all():
            existing_keys_by_prop.setdefault(str(pid), set()).add(str(skey))

        dna_rows = (
            db.execute(
                select(ProposalDNARecord).where(
                    ProposalDNARecord.proposal_id.in_(proposal_ids)
                )
            )
            .scalars()
            .all()
        )

        backfilled = 0
        for dna_rec in dna_rows:
            if backfilled >= max_backfill:
                break
            texts = extract_section_texts(dna_rec.dna_payload)
            expected = {k for k in EMBEDDING_SECTIONS if texts.get(k) is not None}
            current = existing_keys_by_prop.get(dna_rec.proposal_id, set())
            if expected.issubset(current) and "tech_stack" not in current:
                continue
            EmbeddingService.embed_proposal(
                db,
                workspace_id=workspace_id,
                proposal_id=dna_rec.proposal_id,
                dna=dna_rec.dna_payload,
                settings=settings,
                provider=provider,
            )
            backfilled += 1

        if backfilled > 0:
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            logger.info(
                "Backfilled 10-factor section embeddings for %d proposal(s) in workspace %s "
                "(%.1f ms).",
                backfilled,
                workspace_id,
                elapsed_ms,
            )
        return backfilled

    @staticmethod
    def backfill_workspace(
        db: Session,
        *,
        workspace_id: str,
        workspace_slug: str,
        settings: Settings,
        provider: EmbeddingProvider | None = None,
    ) -> int:
        """Embed any DNA_EXTRACTED proposals in the workspace missing full embeddings."""
        embedded_ids = set(
            db.execute(
                select(ProposalEmbedding.proposal_id).where(
                    ProposalEmbedding.workspace_id == workspace_id,
                    ProposalEmbedding.section_key == "full",
                )
            )
            .scalars()
            .all()
        )
        rows = (
            db.execute(
                select(Proposal, ProposalDNARecord)
                .join(ProposalDNARecord, ProposalDNARecord.proposal_id == Proposal.id)
                .where(
                    Proposal.tenant_id == workspace_slug,
                    Proposal.status == ProposalStatus.DNA_EXTRACTED,
                )
            )
            .all()
        )
        count = 0
        for proposal, dna_rec in rows:
            if proposal.id in embedded_ids:
                continue
            EmbeddingService.embed_proposal(
                db,
                workspace_id=workspace_id,
                proposal_id=proposal.id,
                dna=dna_rec.dna_payload,
                settings=settings,
                provider=provider,
            )
            count += 1
        return count
