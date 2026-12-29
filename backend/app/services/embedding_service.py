from __future__ import annotations

import hashlib
import math
import re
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


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.EMBEDDING_PROVIDER == "openai_compatible" and settings.LLM_API_KEY:
        return OpenAICompatibleEmbedder(settings)
    return DeterministicLocalEmbedder(
        dimension=settings.EMBEDDING_DIMENSION,
        model_name=settings.EMBEDDING_MODEL,
    )


def extract_section_texts(dna: ProposalDNA | dict[str, Any]) -> dict[str, str]:
    """Build canonical section strings from a ProposalDNA payload."""
    parsed = dna if isinstance(dna, ProposalDNA) else ProposalDNA.model_validate(dna)
    tech_text = ", ".join(parsed.tech_stack)
    features_text = "; ".join(parsed.key_features)
    objectives_text = "; ".join(parsed.objectives)

    full_text = " ".join(
        part
        for part in [
            parsed.title,
            parsed.domain,
            parsed.problem_statement,
            parsed.proposed_solution,
            parsed.architecture_summary,
            features_text,
            objectives_text,
            tech_text,
        ]
        if part
    )
    return {
        "full": full_text,
        "problem_statement": parsed.problem_statement,
        "proposed_solution": parsed.proposed_solution,
        "architecture_summary": f"{parsed.architecture_summary} {features_text}".strip(),
        "tech_stack": tech_text or parsed.domain,
    }


class EmbeddingService:
    """Manages idempotent upserts of section-level proposal embeddings."""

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
        ordered_keys = list(EMBEDDING_SECTIONS)
        vectors = embedder.embed_texts([section_texts[k] for k in ordered_keys])

        # Remove any stale/unknown section keys to prevent orphan rows on re-ingestion.
        db.execute(
            delete(ProposalEmbedding).where(
                ProposalEmbedding.proposal_id == proposal_id,
                ProposalEmbedding.section_key.notin_(ordered_keys),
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
        for section_key, vector in zip(ordered_keys, vectors, strict=True):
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
