from __future__ import annotations

from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, Field


class AuthorInfo(BaseModel):
    """Structured author entry supporting optional student/team identifiers."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, description="Full name of the author/student.")
    identifier: str | None = Field(
        default=None,
        description="Optional student roll number, registration ID, or affiliation ID.",
    )


class ExtractionMetadata(BaseModel):
    """Provenance and quality metadata recorded alongside extracted Proposal DNA."""

    model_config = ConfigDict(extra="forbid")

    extractor_provider: str = Field(
        ..., description="Provider identifier (e.g., mock, openai_compatible, groq, gemini)."
    )
    extractor_model: str = Field(
        ..., description="Model or heuristic version used for DNA extraction."
    )
    schema_version: str = Field(default="1.0", description="ProposalDNA schema version.")
    extracted_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp when DNA extraction completed.",
    )
    source_page_count: int = Field(default=0, ge=0, description="Source document page count.")
    detected_sections: list[str] = Field(
        default_factory=list,
        description="Canonical sections identified during document parsing.",
    )
    skipped_boilerplate_pages: list[int] = Field(
        default_factory=list,
        description="1-based page numbers skipped as TOC or declaration boilerplate.",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Non-blocking extraction notes (e.g., sparse sections, duplicate hash).",
    )


class ProposalDNA(BaseModel):
    """Strict structured DNA representation of an ingested project proposal."""

    model_config = ConfigDict(extra="forbid")

    title: str = Field(..., min_length=1, description="Proposal title.")
    authors: list[AuthorInfo] = Field(
        default_factory=list, description="List of proposal authors / student members."
    )
    supervisor: str | None = Field(
        default=None, description="Project supervisor or advisor name, if present."
    )
    session_or_term: str | None = Field(
        default=None, description="Academic session, cohort, or term (e.g., 2022-2026)."
    )
    domain: str = Field(..., min_length=1, description="Primary domain or application area.")
    problem_statement: str = Field(
        ..., description="Core problem statement addressed by the proposal."
    )
    proposed_solution: str = Field(
        ...,
        description=(
            "Synthesized description of the proposed solution (drawn from Abstract, "
            "Introduction, Methodology, or dedicated solution section)."
        ),
    )
    research_questions: list[str] = Field(
        default_factory=list, description="Explicit research questions, if stated."
    )
    objectives: list[str] = Field(
        default_factory=list, description="Concrete project objectives or goals."
    )
    key_features: list[str] = Field(
        default_factory=list, description="Core system capabilities or deliverables."
    )
    tech_stack: list[str] = Field(
        default_factory=list,
        description="Identified frameworks, languages, databases, and tools.",
    )
    datasets_or_inputs: list[str] = Field(
        default_factory=list,
        description="Datasets, corpora, sensors, or external inputs referenced.",
    )
    architecture_summary: str = Field(
        ..., description="High-level summary of the system/methodology architecture."
    )
    extraction_metadata: ExtractionMetadata = Field(
        ..., description="Extraction provenance, detected structure, and warnings."
    )
