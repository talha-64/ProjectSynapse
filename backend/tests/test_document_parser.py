from __future__ import annotations

import pytest

from app.services.document_parser import (
    DocumentParseError,
    DocumentParser,
    compute_sha256,
)
from tests.conftest import (
    make_fyp_proposal_docx_bytes,
    make_fyp_proposal_pdf_bytes,
    make_image_only_pdf_bytes,
)


def test_compute_sha256_is_deterministic() -> None:
    digest_a = compute_sha256(b"synapse-proposal")
    digest_b = compute_sha256(b"synapse-proposal")
    assert digest_a == digest_b
    assert len(digest_a) == 64


def test_parse_multi_section_fyp_pdf_filters_toc_and_declaration() -> None:
    parser = DocumentParser()
    pdf_bytes = make_fyp_proposal_pdf_bytes()

    parsed = parser.parse(pdf_bytes, "fyp_proposal.pdf")

    assert parsed.file_type == "pdf"
    assert parsed.page_count == 6
    assert "Synapse Proposal Intelligence" in parsed.cover_text
    assert "Dr. Tariq Mahmood" in parsed.cover_text

    # Page 2 (TOC) and Page 6 (Declaration) should be skipped as boilerplate.
    assert 2 in parsed.skipped_boilerplate_pages
    assert 6 in parsed.skipped_boilerplate_pages
    assert "Anti-Plagiarism Undertaking" not in parsed.cleaned_text

    # Core sections preserved.
    assert "abstract" in parsed.sections
    assert "introduction" in parsed.sections
    assert "problem_statement" in parsed.sections
    assert "research_questions" in parsed.sections
    assert "objectives" in parsed.sections
    assert "methodology" in parsed.sections
    assert "testing" in parsed.sections
    assert "gantt_chart" in parsed.sections


def test_parse_fyp_docx_extracts_cover_table_and_sections() -> None:
    parser = DocumentParser()
    docx_bytes = make_fyp_proposal_docx_bytes()

    parsed = parser.parse(docx_bytes, "smart_campus.docx")

    assert parsed.file_type == "docx"
    assert parsed.page_count >= 1
    assert "Hamza Raza" in parsed.cover_text
    assert "21F-2011" in parsed.cover_text
    assert "Dr. Nadia Hussain" in parsed.cover_text
    assert "abstract" in parsed.sections
    assert "problem_statement" in parsed.sections
    assert "objectives" in parsed.sections
    assert "methodology" in parsed.sections
    assert "hereby declare" not in parsed.cleaned_text.lower()


def test_parse_rejects_empty_corrupt_and_image_only_files() -> None:
    parser = DocumentParser()

    with pytest.raises(DocumentParseError, match="empty"):
        parser.parse(b"", "empty.pdf")

    with pytest.raises(DocumentParseError, match="corrupt"):
        parser.parse(b"not-a-real-pdf", "broken.pdf")

    with pytest.raises(DocumentParseError, match="corrupt"):
        parser.parse(b"not-a-real-docx", "broken.docx")

    with pytest.raises(DocumentParseError, match="scanned/image-only"):
        parser.parse(make_image_only_pdf_bytes(), "scanned.pdf")
