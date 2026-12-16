from __future__ import annotations

import hashlib
import io
import re
from typing import Literal
from zipfile import BadZipFile

import docx
import fitz
from docx.document import Document as DocxDocument
from docx.oxml.table import CT_Tbl
from docx.oxml.text.paragraph import CT_P
from docx.table import Table
from docx.text.paragraph import Paragraph
from pydantic import BaseModel, Field


class DocumentParseError(ValueError):
    """Raised when an uploaded proposal cannot be parsed into usable text."""


class ParsedDocument(BaseModel):
    """Structured output of the document parsing stage."""

    filename: str
    file_type: Literal["pdf", "docx"]
    page_count: int = Field(ge=0)
    cover_text: str = ""
    cleaned_text: str = ""
    sections: dict[str, str] = Field(default_factory=dict)
    tables_text: list[str] = Field(default_factory=list)
    skipped_boilerplate_pages: list[int] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


_MIN_EXTRACTABLE_ALNUM_CHARS = 50

# Patterns for identifying boilerplate pages/blocks in academic & FYP proposals.
_TOC_HEADER_RE = re.compile(
    r"^\s*(table\s+of\s+contents|contents|list\s+of\s+figures|list\s+of\s+tables)\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_DOT_LEADER_LINE_RE = re.compile(r"(\.{3,}|\s{3,})\s*\d+\s*$")
_DECLARATION_MARKERS = (
    "declaration",
    "certificate of approval",
    "anti-plagiarism",
    "plagiarism undertaking",
    "supervisor signature",
    "student signature",
    "external examiner",
    "internal examiner",
    "hereby declare that",
    "sign-off",
)
_COVER_MARKERS = (
    "submitted by",
    "supervised by",
    "supervisor",
    "final year project",
    "fyp",
    "session",
    "department of",
    "faculty of",
    "group members",
    "project title",
    "roll no",
    "reg no",
    "registration",
)

# Canonical section heading patterns (supports numbered and unnumbered headings).
_SECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("abstract", re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+)?abstract\b", re.IGNORECASE)),
    ("background", re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+)?background\b", re.IGNORECASE)),
    (
        "introduction",
        re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+)?introduction(?:\s*&\s*background)?\b", re.IGNORECASE),
    ),
    (
        "problem_statement",
        re.compile(
            r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:problem\s+statement|statement\s+of\s+(?:the\s+)?problem|problem\s+definition)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "proposed_solution",
        re.compile(
            r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:proposed\s+solution|proposed\s+system|solution\s+overview)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "research_questions",
        re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+)?research\s+questions?\b", re.IGNORECASE),
    ),
    (
        "objectives",
        re.compile(
            r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:project\s+|research\s+|aims?\s+and\s+)?objectives?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "architecture",
        re.compile(
            r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:system\s+|software\s+|technical\s+)?architecture(?:\s+and\s+design)?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "methodology",
        re.compile(
            r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:proposed\s+)?methodology(?:\s*(?:&|and)\s*architecture)?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "testing",
        re.compile(
            r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:testing|evaluation|validation|testing\s*(?:&|and)\s*results?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "results",
        re.compile(
            r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:expected\s+)?results?(?:\s*(?:&|and)\s*discussion)?\b",
            re.IGNORECASE,
        ),
    ),
    (
        "gantt_chart",
        re.compile(
            r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:gantt\s+chart|project\s+timeline|work\s+plan|schedule)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "references",
        re.compile(r"^(?:\d+(?:\.\d+)*\.?\s+)?(?:references|bibliography)\b", re.IGNORECASE),
    ),
]


def compute_sha256(data: bytes) -> str:
    """Compute hex-encoded SHA-256 digest of raw file bytes."""
    return hashlib.sha256(data).hexdigest()


def _normalize_whitespace(text: str) -> str:
    """Normalize line endings, hyphenated line breaks, and excessive blank lines."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Rejoin words broken across lines with trailing hyphens.
    text = re.sub(r"([A-Za-z])-\n([A-Za-z])", r"\1\2", text)
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.split("\n")]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def _is_toc_page(page_text: str) -> bool:
    """Detect Table of Contents / List of Figures / List of Tables pages."""
    lines = [ln.strip() for ln in page_text.splitlines() if ln.strip()]
    if not lines:
        return False
    has_toc_header = bool(_TOC_HEADER_RE.search("\n".join(lines[:5])))
    dot_leader_count = sum(1 for ln in lines if _DOT_LEADER_LINE_RE.search(ln))
    if has_toc_header and (dot_leader_count >= 2 or len(lines) <= 40):
        return True
    if len(lines) >= 4 and (dot_leader_count / len(lines)) >= 0.45:
        return True
    return False


def _is_declaration_page(page_text: str, page_index: int, total_pages: int) -> bool:
    """Detect trailing declaration, plagiarism undertaking, or sign-off pages."""
    if total_pages <= 1:
        return False
    # Only treat as trailing boilerplate if in the final 2 pages of a multi-page doc.
    if page_index < max(1, total_pages - 2):
        return False
    lowered = page_text.lower()
    hits = sum(1 for marker in _DECLARATION_MARKERS if marker in lowered)
    return hits >= 2 or (
        hits >= 1
        and re.search(
            r"^\s*(declaration|certificate\s+of\s+approval|sign-off)\b",
            page_text,
            re.IGNORECASE | re.MULTILINE,
        )
        is not None
    )


def _looks_like_cover_page(page_text: str, total_pages: int) -> bool:
    """Heuristic to separate a university/project cover page from main body sections."""
    if total_pages <= 1:
        return False
    lowered = page_text.lower()
    marker_hits = sum(1 for marker in _COVER_MARKERS if marker in lowered)
    # If the page already starts numbered body sections like "1. Abstract",
    # do not treat it purely as a cover page.
    has_numbered_body = bool(
        re.search(
            r"^\s*1\.\s+(abstract|introduction|problem)\b",
            page_text,
            re.IGNORECASE | re.MULTILINE,
        )
    )
    if has_numbered_body:
        return False
    return marker_hits >= 2 or (marker_hits >= 1 and len(page_text) < 1200)


def _match_section_heading(line: str) -> str | None:
    """Return canonical section name if line looks like a section heading."""
    candidate = line.strip().rstrip(":").strip()
    if not candidate or len(candidate) > 95:
        return None
    # Ignore TOC dot-leader lines if any leaked through.
    if _DOT_LEADER_LINE_RE.search(candidate):
        return None
    for canonical, pattern in _SECTION_PATTERNS:
        if pattern.match(candidate):
            # Ensure it's a heading, not a full sentence starting with the word.
            words = candidate.split()
            if len(words) <= 10 and not candidate.endswith("."):
                return canonical
    return None


def _segment_sections(body_text: str) -> dict[str, str]:
    """Segment cleaned body text into canonical section buckets."""
    sections: dict[str, list[str]] = {}
    current_section = "other"

    for raw_line in body_text.splitlines():
        line = raw_line.strip()
        if not line:
            if current_section in sections and sections[current_section]:
                sections[current_section].append("")
            continue

        matched = _match_section_heading(line)
        if matched is not None:
            current_section = matched
            sections.setdefault(current_section, [])
            continue

        sections.setdefault(current_section, []).append(line)

    result: dict[str, str] = {}
    for key, lines in sections.items():
        text = _normalize_whitespace("\n".join(lines))
        if text:
            result[key] = text
    return result


def _count_alnum(text: str) -> int:
    return sum(1 for ch in text if ch.isalnum())


class DocumentParser:
    """Page-aware PDF (`PyMuPDF`) and DOCX (`python-docx`) proposal parser."""

    def parse(self, data: bytes, filename: str) -> ParsedDocument:
        if not data:
            raise DocumentParseError("Uploaded file is empty.")

        lower_name = filename.lower()
        if lower_name.endswith(".pdf"):
            return self._parse_pdf(data, filename)
        if lower_name.endswith(".docx"):
            return self._parse_docx(data, filename)
        raise DocumentParseError(
            f"Unsupported file format for '{filename}'. Only PDF and DOCX are supported."
        )

    def _parse_pdf(self, data: bytes, filename: str) -> ParsedDocument:
        try:
            doc = fitz.open(stream=data, filetype="pdf")
        except Exception as exc:
            raise DocumentParseError(
                f"Failed to open PDF '{filename}': corrupt or invalid file."
            ) from exc

        try:
            if doc.is_encrypted:
                # Attempt empty-password decrypt; fail cleanly if password-protected.
                if not doc.authenticate(""):
                    raise DocumentParseError(
                        f"PDF '{filename}' is password-protected and cannot be parsed."
                    )

            page_count = doc.page_count
            if page_count == 0:
                raise DocumentParseError(f"PDF '{filename}' contains 0 pages.")

            page_texts: list[str] = []
            tables_text: list[str] = []
            for page in doc:
                # Sort text blocks top-to-bottom, left-to-right for multi-column stability.
                blocks = page.get_text("blocks", sort=True)
                text_blocks = [
                    str(b[4]).strip()
                    for b in blocks
                    if len(b) >= 5 and str(b[4]).strip()
                ]
                page_text = _normalize_whitespace("\n".join(text_blocks))
                page_texts.append(page_text)

                # Extract tables when PyMuPDF table finder is available.
                if hasattr(page, "find_tables"):
                    try:
                        found_tables = page.find_tables()
                        for tbl in found_tables.tables:
                            rows = tbl.extract()
                            rendered = "\n".join(
                                " | ".join((cell or "").strip() for cell in row)
                                for row in rows
                                if any(cell and cell.strip() for cell in row)
                            )
                            if rendered.strip():
                                tables_text.append(rendered.strip())
                    except Exception:
                        # Table extraction is best-effort; never fail text parsing on table noise.
                        pass
        finally:
            doc.close()

        full_alnum = _count_alnum("\n".join(page_texts))
        if full_alnum < _MIN_EXTRACTABLE_ALNUM_CHARS:
            raise DocumentParseError(
                f"PDF '{filename}' has insufficient extractable text ({full_alnum} chars). "
                "It may be a scanned/image-only PDF; OCR is not enabled in this slice."
            )

        cover_text = ""
        body_pages: list[str] = []
        skipped_boilerplate_pages: list[int] = []
        warnings: list[str] = []

        for idx, text in enumerate(page_texts):
            page_num = idx + 1
            if not text:
                continue
            if idx == 0 and _looks_like_cover_page(text, page_count):
                cover_text = text
                continue
            if _is_toc_page(text):
                skipped_boilerplate_pages.append(page_num)
                continue
            if _is_declaration_page(text, idx, page_count):
                skipped_boilerplate_pages.append(page_num)
                continue
            body_pages.append(text)

        if not body_pages and cover_text:
            # Fallback if a single/short PDF was classified entirely as cover.
            body_pages.append(cover_text)
            warnings.append("Document had no separate body pages; parsed cover content as body.")

        cleaned_text = _normalize_whitespace("\n\n".join(body_pages))
        sections = _segment_sections(cleaned_text)

        return ParsedDocument(
            filename=filename,
            file_type="pdf",
            page_count=page_count,
            cover_text=cover_text,
            cleaned_text=cleaned_text,
            sections=sections,
            tables_text=tables_text,
            skipped_boilerplate_pages=skipped_boilerplate_pages,
            warnings=warnings,
        )

    def _parse_docx(self, data: bytes, filename: str) -> ParsedDocument:
        try:
            doc: DocxDocument = docx.Document(io.BytesIO(data))
        except (BadZipFile, Exception) as exc:
            raise DocumentParseError(
                f"Failed to open DOCX '{filename}': corrupt or invalid Word document."
            ) from exc

        blocks: list[tuple[str, str]] = []  # (kind: "para" | "table", text)
        tables_text: list[str] = []

        # Iterate XML body children in document order to preserve cover tables & headings.
        for child in doc.element.body.iterchildren():
            if isinstance(child, CT_P):
                para = Paragraph(child, doc)
                text = para.text.strip()
                if text:
                    blocks.append(("para", text))
            elif isinstance(child, CT_Tbl):
                table = Table(child, doc)
                rows_rendered: list[str] = []
                for row in table.rows:
                    cells = [c.text.strip().replace("\n", " ") for c in row.cells]
                    if any(cells):
                        rows_rendered.append(" | ".join(cells))
                if rows_rendered:
                    table_str = "\n".join(rows_rendered)
                    tables_text.append(table_str)
                    blocks.append(("table", table_str))

        combined_raw = "\n".join(text for _, text in blocks)
        if _count_alnum(combined_raw) < _MIN_EXTRACTABLE_ALNUM_CHARS:
            raise DocumentParseError(
                f"DOCX '{filename}' contains insufficient extractable text."
            )

        # Split leading cover content (before first recognized body section or TOC) from body.
        cover_lines: list[str] = []
        body_lines: list[str] = []
        in_body = False
        in_toc = False
        in_declaration = False

        for _, text in blocks:
            lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
            for ln in lines:
                if _TOC_HEADER_RE.match(ln):
                    in_toc = True
                    continue

                matched_section = _match_section_heading(ln)
                if matched_section is not None:
                    in_toc = False
                    in_declaration = False
                    in_body = True
                    body_lines.append(ln)
                    continue

                if in_toc:
                    if _DOT_LEADER_LINE_RE.search(ln):
                        continue
                    # Non-TOC line ends TOC block.
                    in_toc = False

                if in_body and re.match(
                    r"^(declaration|certificate\s+of\s+approval|sign-off|plagiarism\s+undertaking)\b",
                    ln,
                    re.IGNORECASE,
                ):
                    in_declaration = True
                    continue

                if in_declaration:
                    continue

                if not in_body:
                    cover_lines.append(ln)
                else:
                    body_lines.append(ln)

        cover_text = _normalize_whitespace("\n".join(cover_lines))
        if not body_lines:
            body_lines = cover_lines
            cover_text = ""

        cleaned_text = _normalize_whitespace("\n".join(body_lines))
        sections = _segment_sections(cleaned_text)

        # Estimate page count conservatively for DOCX (since Word pagination is render-dependent).
        approx_pages = max(1, (len(combined_raw) // 2200) + 1)

        return ParsedDocument(
            filename=filename,
            file_type="docx",
            page_count=approx_pages,
            cover_text=cover_text,
            cleaned_text=cleaned_text,
            sections=sections,
            tables_text=tables_text,
            skipped_boilerplate_pages=[],
            warnings=[],
        )
