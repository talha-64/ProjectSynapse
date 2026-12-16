from __future__ import annotations

import json

import httpx
import pytest

from app.schemas.proposal_dna import ProposalDNA
from app.services.dna_extractor import (
    DNAExtractionError,
    LLMProposalDNAExtractor,
    MockDNAExtractor,
)
from app.services.document_parser import DocumentParser, ParsedDocument
from tests.conftest import make_fyp_proposal_docx_bytes, make_fyp_proposal_pdf_bytes


def test_mock_extractor_synthesizes_proposed_solution_without_false_warning() -> None:
    parser = DocumentParser()
    parsed = parser.parse(make_fyp_proposal_pdf_bytes(), "fyp_proposal.pdf")

    extractor = MockDNAExtractor()
    dna = extractor.extract(parsed)

    assert isinstance(dna, ProposalDNA)
    assert "Synapse Proposal Intelligence" in dna.title
    assert len(dna.authors) == 3
    assert dna.authors[0].name == "Ayesha Khan"
    assert dna.authors[0].identifier == "21F-1042"
    assert dna.supervisor == "Dr. Tariq Mahmood"
    assert dna.session_or_term == "2022-2026"
    assert "Manual screening" in dna.problem_statement

    # Synthesized from Abstract, Introduction, and Methodology without a standalone heading.
    assert "multi-tenant Proposal Intelligence" in dna.proposed_solution
    assert not any("proposed solution" in w.lower() for w in dna.extraction_metadata.warnings)

    assert len(dna.research_questions) == 2
    assert len(dna.objectives) == 3
    assert "FastAPI" in dna.tech_stack
    assert "PostgreSQL" in dna.tech_stack
    assert "MinIO" in dna.tech_stack
    assert len(dna.datasets_or_inputs) >= 1


def test_mock_extractor_warns_only_when_solution_sections_are_missing_or_sparse() -> None:
    sparse_doc = ParsedDocument(
        filename="minimal.pdf",
        file_type="pdf",
        page_count=1,
        cover_text="Project Title: Minimal Test Proposal",
        cleaned_text="Problem Statement\nThis is a brief problem statement without methodology.",
        sections={
            "problem_statement": "This is a brief problem statement without methodology."
        },
    )
    dna = MockDNAExtractor().extract(sparse_doc)
    assert any("proposed solution" in w.lower() for w in dna.extraction_metadata.warnings)


def test_mock_extractor_handles_docx_cover_table() -> None:
    parser = DocumentParser()
    parsed = parser.parse(make_fyp_proposal_docx_bytes(), "smart_campus.docx")
    dna = MockDNAExtractor().extract(parsed)

    assert "Smart Campus Energy Forecasting System" in dna.title
    assert len(dna.authors) == 2
    assert dna.supervisor == "Dr. Nadia Hussain"
    assert "PyTorch" in dna.tech_stack
    assert "PostgreSQL" in dna.tech_stack


def test_llm_extractor_retries_once_on_schema_validation_error() -> None:
    parser = DocumentParser()
    parsed = parser.parse(make_fyp_proposal_pdf_bytes(), "fyp_proposal.pdf")

    calls = {"count": 0}
    valid_payload = {
        "title": "Synapse Proposal Intelligence Platform",
        "authors": [{"name": "Ayesha Khan", "identifier": "21F-1042"}],
        "supervisor": "Dr. Tariq Mahmood",
        "session_or_term": "2022-2026",
        "domain": "Education Technology",
        "problem_statement": "Manual screening fails to detect duplicate proposals.",
        "proposed_solution": "Multi-tenant ingestion and Proposal DNA extraction platform.",
        "research_questions": ["How accurately can DNA be extracted?"],
        "objectives": ["Build tenant-scoped ingestion pipeline."],
        "key_features": ["PDF/DOCX parsing", "DNA extraction"],
        "tech_stack": ["FastAPI", "React", "PostgreSQL"],
        "datasets_or_inputs": ["120 anonymized FYP documents"],
        "architecture_summary": "FastAPI + PyMuPDF + PostgreSQL + MinIO.",
        "extraction_metadata": {"warnings": []},
    }

    def _mock_transport(request: httpx.Request) -> httpx.Response:
        calls["count"] += 1
        if calls["count"] == 1:
            # First attempt returns invalid JSON missing required fields.
            bad_content = json.dumps({"title": "Incomplete"})
            return httpx.Response(
                200,
                json={"choices": [{"message": {"content": bad_content}}]},
            )
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(valid_payload)}}]},
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(_mock_transport))
    extractor = LLMProposalDNAExtractor(
        provider="openai_compatible",
        api_key="test-key",
        model="gpt-4o-mini",
        http_client=mock_client,
    )

    dna = extractor.extract(parsed)
    assert calls["count"] == 2
    assert dna.title == "Synapse Proposal Intelligence Platform"
    assert dna.extraction_metadata.extractor_provider == "openai_compatible"
    assert dna.extraction_metadata.extractor_model == "gpt-4o-mini"


def test_llm_extractor_requires_api_key() -> None:
    with pytest.raises(DNAExtractionError, match="LLM_API_KEY"):
        LLMProposalDNAExtractor(provider="groq", api_key="", model="llama-3.3-70b-versatile")


def test_groq_extractor_uses_default_base_url_bearer_auth_and_surfaces_errors() -> None:
    parser = DocumentParser()
    parsed = parser.parse(make_fyp_proposal_pdf_bytes(), "fyp_proposal.pdf")
    secret_key = "gsk_super_secret_test_key"
    captured: dict[str, object] = {}

    def _mock_transport(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["auth_header"] = request.headers.get("authorization")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            401,
            request=request,
            json={"error": {"message": "Invalid API Key"}},
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(_mock_transport))
    extractor = LLMProposalDNAExtractor(
        provider="groq",
        api_key=secret_key,
        model="llama-3.3-70b-versatile",
        http_client=mock_client,
    )

    with pytest.raises(DNAExtractionError) as exc_info:
        extractor.extract(parsed)

    assert captured["url"] == "https://api.groq.com/openai/v1/chat/completions"
    assert captured["auth_header"] == f"Bearer {secret_key}"
    assert isinstance(captured["body"], dict)
    assert captured["body"]["model"] == "llama-3.3-70b-versatile"
    assert captured["body"]["response_format"] == {"type": "json_object"}
    assert secret_key not in str(exc_info.value)
    assert "Invalid API Key" in str(exc_info.value)


def test_gemini_extractor_uses_header_and_does_not_leak_api_key_in_errors() -> None:
    parser = DocumentParser()
    parsed = parser.parse(make_fyp_proposal_pdf_bytes(), "fyp_proposal.pdf")
    secret_key = "AIza_super_secret_test_key"
    captured: dict[str, object] = {}

    def _mock_transport(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["api_key_header"] = request.headers.get("x-goog-api-key")
        return httpx.Response(
            404,
            request=request,
            json={"error": {"message": "Model not found"}},
        )

    mock_client = httpx.Client(transport=httpx.MockTransport(_mock_transport))
    extractor = LLMProposalDNAExtractor(
        provider="gemini",
        api_key=secret_key,
        model="gemini-3.5-flash-lite",
        http_client=mock_client,
    )

    with pytest.raises(DNAExtractionError) as exc_info:
        extractor.extract(parsed)

    assert (
        captured["url"]
        == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent"
    )
    assert captured["api_key_header"] == secret_key
    assert secret_key not in str(captured["url"])
    assert secret_key not in str(exc_info.value)
    assert "Model not found" in str(exc_info.value)
