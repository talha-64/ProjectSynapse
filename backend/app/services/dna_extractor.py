from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

import httpx
from pydantic import ValidationError

from app.core.config import Settings
from app.schemas.proposal_dna import AuthorInfo, ExtractionMetadata, ProposalDNA
from app.services.document_parser import ParsedDocument


class DNAExtractionError(RuntimeError):
    """Raised when Proposal DNA extraction fails."""


class ProposalDNAExtractor(Protocol):
    """Protocol for Proposal DNA extraction implementations."""

    def extract(self, parsed_doc: ParsedDocument) -> ProposalDNA: ...


# Curated technology taxonomy for deterministic offline extraction.
_TECH_KEYWORDS: list[tuple[str, str]] = [
    ("python", "Python"),
    ("fastapi", "FastAPI"),
    ("django", "Django"),
    ("flask", "Flask"),
    ("node.js", "Node.js"),
    ("nodejs", "Node.js"),
    ("express", "Express"),
    ("react native", "React Native"),
    ("react", "React"),
    ("next.js", "Next.js"),
    ("vue", "Vue.js"),
    ("angular", "Angular"),
    ("tailwind", "Tailwind CSS"),
    ("typescript", "TypeScript"),
    ("javascript", "JavaScript"),
    ("flutter", "Flutter"),
    ("expo", "Expo"),
    ("postgresql", "PostgreSQL"),
    ("postgres", "PostgreSQL"),
    ("pgvector", "pgvector"),
    ("mongodb", "MongoDB"),
    ("mysql", "MySQL"),
    ("redis", "Redis"),
    ("neo4j", "Neo4j"),
    ("minio", "MinIO"),
    ("aws s3", "AWS S3"),
    ("docker", "Docker"),
    ("kubernetes", "Kubernetes"),
    ("pytorch", "PyTorch"),
    ("tensorflow", "TensorFlow"),
    ("scikit-learn", "scikit-learn"),
    ("opencv", "OpenCV"),
    ("huggingface", "Hugging Face"),
    ("langchain", "LangChain"),
    ("pydantic", "Pydantic"),
    ("sqlalchemy", "SQLAlchemy"),
    ("pymupdf", "PyMuPDF"),
    ("d3.js", "D3.js"),
    ("umap", "UMAP"),
    ("graphql", "GraphQL"),
    ("firebase", "Firebase"),
    ("arduino", "Arduino"),
    ("raspberry pi", "Raspberry Pi"),
    ("solidity", "Solidity"),
]

_DOMAIN_SIGNALS: dict[str, tuple[str, ...]] = {
    "Artificial Intelligence & Machine Learning": (
        "machine learning",
        "deep learning",
        "neural network",
        "llm",
        "large language model",
        "nlp",
        "natural language",
        "computer vision",
        "transformer",
        "classification",
        "novelty",
        "embedding",
    ),
    "Healthcare & Medical Informatics": (
        "hospital",
        "patient",
        "clinical",
        "diagnosis",
        "medical",
        "radiology",
        "mri",
        "ecg",
        "telemedicine",
        "healthcare",
    ),
    "Education Technology (EdTech)": (
        "university",
        "student",
        "curriculum",
        "grading",
        "academic",
        "proposal",
        "fyp",
        "classroom",
        "e-learning",
        "plagiarism",
    ),
    "FinTech & Blockchain": (
        "fintech",
        "blockchain",
        "smart contract",
        "payment",
        "fraud detection",
        "banking",
        "cryptocurrency",
        "ledger",
    ),
    "Cybersecurity": (
        "intrusion",
        "malware",
        "vulnerability",
        "encryption",
        "zero trust",
        "phishing",
        "cybersecurity",
        "threat",
    ),
    "IoT & Embedded Systems": (
        "iot",
        "sensor",
        "microcontroller",
        "raspberry pi",
        "arduino",
        "telemetry",
        "smart home",
        "mqtt",
    ),
}

_STUDENT_ID_RE = re.compile(
    r"\b(?:(?:FA|SP)?\d{2}[A-Z]?-[A-Z]{2,5}-\d{2,5}|\d{2}[A-Z]-\d{3,5}|[A-Z]{2,5}-\d{4}-\d{2,5}|ID[:\s]*\d{4,10})\b",
    re.IGNORECASE,
)
_LIST_ITEM_RE = re.compile(r"^\s*(?:[-•*]|\d+[.)]|RQ\d+[:.)]?|O\d+[:.)]?)\s+(.+)$", re.IGNORECASE)
_COVER_NOISE_PREFIXES = (
    "department of",
    "faculty of",
    "school of",
    "university",
    "final year project",
    "project proposal",
    "submitted by",
    "supervised by",
    "supervisor",
    "session",
    "group members",
    "student name",
    "roll no",
    "date",
)


def _first_sentences(text: str, max_chars: int = 450) -> str:
    """Return a clean summary snippet bounded near sentence boundaries."""
    collapsed = re.sub(r"\s+", " ", text).strip()
    if len(collapsed) <= max_chars:
        return collapsed
    cutoff = collapsed[:max_chars]
    last_period = cutoff.rfind(".")
    if last_period > max_chars // 2:
        return cutoff[: last_period + 1].strip()
    return cutoff.rstrip(" ,;:") + "..."


def _extract_list_items(text: str, max_items: int = 8) -> list[str]:
    """Extract bulleted/numbered items or fallback to clean sentences."""
    if not text.strip():
        return []
    items: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = _LIST_ITEM_RE.match(line)
        if match:
            cleaned = match.group(1).strip()
            if len(cleaned) >= 6 and cleaned not in items:
                items.append(cleaned)
    if items:
        return items[:max_items]

    # Fallback: split into sentences if no explicit bullets were found.
    sentences = [
        s.strip()
        for s in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", text).strip())
        if len(s.strip()) >= 15
    ]
    return sentences[: min(4, max_items)]


def _extract_title(parsed_doc: ParsedDocument) -> str:
    """Extract proposal title from cover metadata or first salient heading."""
    if parsed_doc.cover_text:
        for line in parsed_doc.cover_text.splitlines():
            clean = line.strip()
            if not clean:
                continue
            label_match = re.match(
                r"^(?:project\s+title|proposal\s+title|title)\s*[:|-]\s*(.+)$",
                clean,
                re.IGNORECASE,
            )
            if label_match and len(label_match.group(1).strip()) >= 5:
                return label_match.group(1).strip()

        # Look for prominent non-boilerplate line in cover text.
        for line in parsed_doc.cover_text.splitlines():
            clean = line.strip()
            lowered = clean.lower()
            if (
                len(clean) >= 12
                and len(clean) <= 180
                and not any(lowered.startswith(prefix) for prefix in _COVER_NOISE_PREFIXES)
                and not _STUDENT_ID_RE.search(clean)
                and "|" not in clean
            ):
                return clean

    stem = Path(parsed_doc.filename).stem.replace("_", " ").replace("-", " ").strip()
    return stem or "Untitled Proposal"


def _extract_authors(cover_text: str) -> list[AuthorInfo]:
    """Extract author names and optional student IDs from cover page text."""
    if not cover_text:
        return []
    authors: list[AuthorInfo] = []
    seen_names: set[str] = set()

    for raw_line in cover_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        lowered = line.lower()
        if any(
            skip in lowered
            for skip in (
                "supervisor",
                "advisor",
                "session",
                "department",
                "faculty",
                "roll no |",
                "student name |",
            )
        ):
            continue

        # Table-style row: "Alice Smith | 21F-1234"
        if "|" in line:
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) >= 2:
                id_match = _STUDENT_ID_RE.search(parts[1]) or _STUDENT_ID_RE.search(parts[0])
                if id_match:
                    identifier = id_match.group(0)
                    name_part = parts[0] if identifier in parts[1] else parts[1]
                    name_part = re.sub(r"^\d+[.)]\s*", "", name_part).strip()
                    if 3 <= len(name_part) <= 60 and name_part.lower() not in seen_names:
                        seen_names.add(name_part.lower())
                        authors.append(AuthorInfo(name=name_part, identifier=identifier))
                    continue

        # Inline format: "Alice Smith (21F-1234)" or "1. Alice Smith - 21F-1234"
        id_match = _STUDENT_ID_RE.search(line)
        if id_match:
            identifier = id_match.group(0)
            name_part = line[: id_match.start()]
            name_part = re.sub(
                r"^(?:submitted\s+by|authors?|group\s+members?)\s*[:|-]?\s*",
                "",
                name_part,
                flags=re.IGNORECASE,
            )
            name_part = re.sub(r"^\s*(?:[-•*]|\d+[.)])\s*", "", name_part)
            name_part = name_part.strip(" ()-,:|")
            if 3 <= len(name_part) <= 60 and name_part.lower() not in seen_names:
                seen_names.add(name_part.lower())
                authors.append(AuthorInfo(name=name_part, identifier=identifier))

    return authors


def _extract_supervisor(cover_text: str) -> str | None:
    if not cover_text:
        return None
    for line in cover_text.splitlines():
        match = re.search(
            r"(?:supervised\s+by|project\s+supervisor|supervisor|advisor)\s*[:|-]\s*(.+)$",
            line.strip(),
            re.IGNORECASE,
        )
        if match:
            value = match.group(1).strip(" |")
            if value:
                return value
        # Table format: "Supervisor | Dr. Jane Doe"
        if "|" in line and "supervisor" in line.lower():
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) >= 2 and "supervisor" in parts[0].lower():
                return parts[1]
    return None


def _extract_session(cover_text: str) -> str | None:
    if not cover_text:
        return None
    for line in cover_text.splitlines():
        match = re.search(
            r"(?:session|batch|term|academic\s+year)\s*[:|-]\s*(.+)$",
            line.strip(),
            re.IGNORECASE,
        )
        if match:
            value = match.group(1).strip(" |")
            if value:
                return value
        if "|" in line and any(k in line.lower() for k in ("session", "batch", "academic year")):
            parts = [p.strip() for p in line.split("|") if p.strip()]
            if len(parts) >= 2:
                return parts[1]
    return None


def _extract_tech_stack(full_text: str) -> list[str]:
    lowered = full_text.lower()
    found: list[str] = []
    for needle, label in _TECH_KEYWORDS:
        # Word-boundary-aware check to avoid accidental substring hits.
        pattern = r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])"
        if re.search(pattern, lowered) and label not in found:
            found.append(label)
    return found


def _infer_domain(full_text: str) -> str:
    lowered = full_text.lower()
    best_domain = "Software Engineering & Systems"
    best_score = 0
    for domain, keywords in _DOMAIN_SIGNALS.items():
        score = sum(1 for kw in keywords if kw in lowered)
        if score > best_score:
            best_score = score
            best_domain = domain
    return best_domain


def _extract_datasets_or_inputs(full_text: str) -> list[str]:
    candidates: list[str] = []
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", full_text):
        clean = sentence.strip(" -•*")
        lowered = clean.lower()
        if any(
            kw in lowered
            for kw in (
                "dataset",
                "corpus",
                "benchmark",
                "kaggle",
                "public data",
                "input pdf",
                "sensor data",
                "archive",
            )
        ):
            if 15 <= len(clean) <= 220 and clean not in candidates:
                candidates.append(clean)
        if len(candidates) >= 5:
            break
    return candidates


def _synthesize_proposed_solution(
    sections: dict[str, str], cleaned_text: str
) -> tuple[str, list[str]]:
    """Synthesize proposed_solution from dedicated or multi-section FYP content.

    FYP proposals frequently describe the proposed solution across Abstract,
    Introduction, and Methodology rather than under a standalone heading.
    Only warn when relevant sections are genuinely missing or sparse.
    """
    warnings: list[str] = []

    dedicated = sections.get("proposed_solution", "").strip()
    if len(dedicated) >= 40:
        return _first_sentences(dedicated, max_chars=600), warnings

    # Synthesize from Abstract, Introduction, and Methodology.
    source_parts: list[str] = []
    for key in ("abstract", "introduction", "methodology"):
        content = sections.get(key, "").strip()
        if len(content) >= 30:
            source_parts.append(_first_sentences(content, max_chars=260))

    if source_parts:
        synthesized = " ".join(source_parts)
        if len(synthesized) < 60:
            warnings.append(
                "Proposed solution source sections (Abstract/Introduction/Methodology) were sparse."
            )
        return _first_sentences(synthesized, max_chars=700), warnings

    warnings.append(
        "Relevant sections for proposed solution (Proposed Solution, Abstract, "
        "Introduction, Methodology) were missing or sparse."
    )
    fallback = (
        _first_sentences(cleaned_text, max_chars=400)
        if cleaned_text
        else "Not specified in document."
    )
    return fallback, warnings


class MockDNAExtractor:
    """Deterministic offline Proposal DNA extractor for local dev and unit tests."""

    provider_name = "mock"
    model_name = "deterministic-heuristic-v1"

    def extract(self, parsed_doc: ParsedDocument) -> ProposalDNA:
        sections = parsed_doc.sections
        combined_text = "\n\n".join(
            part for part in (parsed_doc.cover_text, parsed_doc.cleaned_text) if part
        )
        warnings = list(parsed_doc.warnings)

        title = _extract_title(parsed_doc)
        authors = _extract_authors(parsed_doc.cover_text)
        supervisor = _extract_supervisor(parsed_doc.cover_text)
        session_or_term = _extract_session(parsed_doc.cover_text)
        domain = _infer_domain(combined_text)

        problem_raw = sections.get("problem_statement", "").strip()
        if problem_raw:
            problem_statement = _first_sentences(problem_raw, max_chars=600)
        else:
            fallback_src = (
                sections.get("background")
                or sections.get("introduction")
                or parsed_doc.cleaned_text
            )
            problem_statement = (
                _first_sentences(fallback_src, max_chars=400) or "Not explicitly stated."
            )
            warnings.append(
                "Dedicated Problem Statement section not detected; inferred from context."
            )

        proposed_solution, solution_warnings = _synthesize_proposed_solution(
            sections, parsed_doc.cleaned_text
        )
        warnings.extend(solution_warnings)

        research_questions = _extract_list_items(sections.get("research_questions", ""))
        objectives = _extract_list_items(sections.get("objectives", ""))

        # Key features can appear in objectives, methodology, or proposed_solution bullets.
        feature_source = "\n".join(
            sections.get(k, "") for k in ("proposed_solution", "methodology", "architecture")
        )
        key_features = _extract_list_items(feature_source, max_items=6)
        if not key_features and objectives:
            key_features = objectives[:4]

        tech_stack = _extract_tech_stack(combined_text)
        datasets_or_inputs = _extract_datasets_or_inputs(parsed_doc.cleaned_text)

        arch_raw = (
            sections.get("architecture")
            or sections.get("methodology")
            or sections.get("testing")
            or parsed_doc.cleaned_text
        )
        architecture_summary = (
            _first_sentences(arch_raw, max_chars=550)
            if arch_raw
            else "Architecture details not explicitly described."
        )

        metadata = ExtractionMetadata(
            extractor_provider=self.provider_name,
            extractor_model=self.model_name,
            schema_version="1.0",
            extracted_at=datetime.now(timezone.utc),
            source_page_count=parsed_doc.page_count,
            detected_sections=sorted(k for k in sections if k != "other"),
            skipped_boilerplate_pages=parsed_doc.skipped_boilerplate_pages,
            warnings=warnings,
        )

        return ProposalDNA(
            title=title,
            authors=authors,
            supervisor=supervisor,
            session_or_term=session_or_term,
            domain=domain,
            problem_statement=problem_statement,
            proposed_solution=proposed_solution,
            research_questions=research_questions,
            objectives=objectives,
            key_features=key_features,
            tech_stack=tech_stack,
            datasets_or_inputs=datasets_or_inputs,
            architecture_summary=architecture_summary,
            extraction_metadata=metadata,
        )


def _strip_markdown_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


class LLMProposalDNAExtractor:
    """Provider-agnostic structured LLM extractor enforcing the ProposalDNA schema."""

    def __init__(
        self,
        provider: str,
        api_key: str,
        model: str,
        base_url: str | None = None,
        timeout_seconds: float = 60.0,
        http_client: httpx.Client | None = None,
    ) -> None:
        if not api_key:
            raise DNAExtractionError(
                f"LLM_API_KEY is required when DNA_EXTRACTOR_PROVIDER='{provider}'."
            )
        self.provider = provider
        self.api_key = api_key
        self.model = model
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds
        self._http_client = http_client

    def _build_system_prompt(self) -> str:
        schema_json = json.dumps(ProposalDNA.model_json_schema(), indent=2)
        return (
            "You are a precision Proposal DNA extraction engine for academic and "
            "software project proposals.\n"
            "Rules:\n"
            "1. Ground EVERY extracted field strictly in the provided proposal text. "
            "Never fabricate details.\n"
            "2. Return ONLY a valid JSON object matching the exact ProposalDNA JSON schema.\n"
            "3. Academic/FYP proposals frequently describe the proposed solution across "
            "Abstract, Introduction, and Methodology rather than under a standalone "
            "'Proposed Solution' heading. Synthesize `proposed_solution` accurately from "
            "those sections; only add a warning to `extraction_metadata.warnings` if "
            "relevant sections are genuinely missing or sparse.\n"
            "4. If an optional scalar field is absent, return null. "
            "If a list field is absent, return [].\n"
            f"JSON Schema:\n{schema_json}"
        )

    def _build_user_prompt(self, parsed_doc: ParsedDocument) -> str:
        # Preserve cover metadata and canonical sections within a safe prompt budget.
        section_chunks: list[str] = []
        for name, content in parsed_doc.sections.items():
            section_chunks.append(f"### SECTION: {name}\n{content[:4000]}")
        sections_block = "\n\n".join(section_chunks) or parsed_doc.cleaned_text[:12000]
        return (
            f"Filename: {parsed_doc.filename}\n"
            f"Page Count: {parsed_doc.page_count}\n"
            f"Detected Sections: {sorted(parsed_doc.sections.keys())}\n"
            f"Skipped Boilerplate Pages: {parsed_doc.skipped_boilerplate_pages}\n\n"
            f"### COVER METADATA\n{parsed_doc.cover_text[:2500]}\n\n"
            f"{sections_block}"
        )

    def _call_provider(self, system_prompt: str, user_prompt: str) -> str:
        client = self._http_client or httpx.Client(timeout=self.timeout_seconds)
        should_close = self._http_client is None
        try:
            if self.provider in {"openai_compatible", "groq"}:
                default_base = (
                    "https://api.groq.com/openai/v1"
                    if self.provider == "groq"
                    else "https://api.openai.com/v1"
                )
                base_url = (self.base_url or default_base).rstrip("/")
                url = f"{base_url}/chat/completions"
                response = client.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": self.model,
                        "temperature": 0.0,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                    },
                )
                response.raise_for_status()
                payload = response.json()
                return str(payload["choices"][0]["message"]["content"])

            if self.provider == "gemini":
                base = (
                    self.base_url or "https://generativelanguage.googleapis.com/v1beta"
                ).rstrip("/")
                url = f"{base}/models/{self.model}:generateContent"
                response = client.post(
                    url,
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": self.api_key,
                    },
                    json={
                        "systemInstruction": {"parts": [{"text": system_prompt}]},
                        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                        "generationConfig": {
                            "temperature": 0.0,
                            "responseMimeType": "application/json",
                        },
                    },
                )
                response.raise_for_status()
                payload = response.json()
                return str(payload["candidates"][0]["content"]["parts"][0]["text"])

            raise DNAExtractionError(f"Unsupported LLM provider: '{self.provider}'")
        except httpx.HTTPStatusError as exc:
            detail = ""
            try:
                err_body = exc.response.json()
                if isinstance(err_body, dict):
                    err_obj = err_body.get("error")
                    if isinstance(err_obj, dict) and err_obj.get("message"):
                        detail = f" — {err_obj['message']}"
            except ValueError:
                pass
            raise DNAExtractionError(
                f"Upstream LLM request failed ({exc.response.status_code}){detail}"
            ) from exc
        except httpx.HTTPError as exc:
            raise DNAExtractionError(f"Upstream LLM request failed: {exc}") from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise DNAExtractionError(f"Unexpected LLM response envelope: {exc}") from exc
        finally:
            if should_close:
                client.close()

    def _hydrate_metadata(self, data: dict[str, Any], parsed_doc: ParsedDocument) -> dict[str, Any]:
        meta = dict(data.get("extraction_metadata") or {})
        meta["extractor_provider"] = self.provider
        meta["extractor_model"] = self.model
        meta["schema_version"] = "1.0"
        meta["extracted_at"] = datetime.now(timezone.utc).isoformat()
        meta["source_page_count"] = parsed_doc.page_count
        meta["detected_sections"] = sorted(k for k in parsed_doc.sections if k != "other")
        meta["skipped_boilerplate_pages"] = parsed_doc.skipped_boilerplate_pages
        existing_warnings = list(meta.get("warnings") or [])
        for w in parsed_doc.warnings:
            if w not in existing_warnings:
                existing_warnings.append(w)
        meta["warnings"] = existing_warnings
        data["extraction_metadata"] = meta
        return data

    def extract(self, parsed_doc: ParsedDocument) -> ProposalDNA:
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(parsed_doc)

        last_error: Exception | None = None
        for attempt in range(2):
            raw_content = self._call_provider(system_prompt, user_prompt)
            cleaned = _strip_markdown_fences(raw_content)
            try:
                parsed_json = json.loads(cleaned)
                if not isinstance(parsed_json, dict):
                    raise ValueError("Expected top-level JSON object.")
                hydrated = self._hydrate_metadata(parsed_json, parsed_doc)
                return ProposalDNA.model_validate(hydrated)
            except (json.JSONDecodeError, ValidationError, ValueError) as exc:
                last_error = exc
                if attempt == 0:
                    user_prompt = (
                        f"{user_prompt}\n\n"
                        f"Your previous JSON output failed schema validation with:\n{exc}\n"
                        "Fix all validation errors and return ONLY valid JSON matching the schema."
                    )

        raise DNAExtractionError(
            f"LLM output failed ProposalDNA schema validation after retry: {last_error}"
        )


def build_dna_extractor(settings: Settings) -> ProposalDNAExtractor:
    """Factory returning the configured ProposalDNAExtractor implementation."""
    if settings.DNA_EXTRACTOR_PROVIDER == "mock":
        return MockDNAExtractor()
    return LLMProposalDNAExtractor(
        provider=settings.DNA_EXTRACTOR_PROVIDER,
        api_key=settings.LLM_API_KEY or "",
        model=settings.LLM_MODEL,
        base_url=settings.LLM_BASE_URL,
        timeout_seconds=settings.LLM_TIMEOUT_SECONDS,
    )
