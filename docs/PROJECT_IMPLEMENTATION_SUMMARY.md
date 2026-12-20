# ProjectSynapse — Complete Project Implementation Summary

> **Repository:** `ProjectSynapse` — Multi-Tenant Proposal Intelligence & Novelty Analysis Platform  
> **Snapshot Date:** 2026-12-19  
> **Latest Commit:** `6af2294` (`Implement Navigtion Bar`)

---

## 1. Executive Summary & Commit Timeline

ProjectSynapse is a multi-tenant proposal intelligence and novelty analysis platform initially validated on university Final Year Project (FYP) proposals while remaining generalizable across domains.

### Implemented Git Milestones
| Commit | Summary | Scope |
|---|---|---|
| `844bd05` | Initial Commit | Root repo setup (`GEMINI.md`, `.gitignore`, Gravitas skill config) |
| `11cff42` | Implement Proposal Ingestion | **Feature Slice 1 (Full-Stack MVP Core)**: Docker Compose (`pgvector` PostgreSQL + MinIO), FastAPI backend, SQLAlchemy + Alembic, `PyMuPDF` + `python-docx` parser, `MockDNAExtractor` & `LLMProposalDNAExtractor`, initial React portal, and automated tests |
| `56bf068` | Implement UI Design for DNA Extraction Module | Added `DESIGN.md` & `AGENTS.md`, Figma SVG icon set, Linear/Stripe/Notion-inspired minimalist workspace UI, viewport-locked split panes, collapsible DNA sections, JSON DNA export, `ProposalStatusBadge`, and layout/component tests |
| `6af2294` | Implement Navigation Bar | Implemented 7-route hash-based workspace navigation (`WorkspaceSidebar`, `WorkspaceUtilityBar`, mobile drawer with keyboard accessibility), live `Settings` view, and interactive UI preview modules for Slices 2–6 |

---

## 2. System Architecture Overview

```mermaid
flowchart LR
    WEB["React + Vite + Tailwind Web Portal\n(7-Route Workspace Shell)"] -->|REST + X-Tenant-ID| API["FastAPI Gateway\n(/api/v1)"]
    API --> SVC["ProposalIngestionService"]
    SVC -->|Raw Files| S3["MinIO / S3 Storage\ntenants/{tid}/proposals/{pid}/{file}"]
    SVC -->|Metadata + DNA JSONB| PG["PostgreSQL 16 (pgvector)\nproposals & proposal_dna"]
    SVC --> PARSER["DocumentParser\nPyMuPDF + python-docx"]
    PARSER --> DNA["ProposalDNAExtractor\nMock / OpenAI-Compatible / Gemini"]
```

### Tech Stack Currently Implemented
- **Backend:** Python 3.10+, FastAPI, Uvicorn, Pydantic v2, `pydantic-settings`, SQLAlchemy 2.0, Alembic, `psycopg[binary]`, `boto3`, `PyMuPDF` (`fitz`), `python-docx`, `python-multipart`, `httpx`, `pytest`, `ruff`.
- **Frontend (`web/`):** React 18, TypeScript, Vite, Tailwind CSS, `lucide-react`, custom Figma SVG icon set, Vitest + `@testing-library/react` + `jsdom`.
- **Infrastructure (`docker/`):** Docker Compose running `pgvector/pgvector:pg16` (PostgreSQL) and `minio/minio` (S3 API + Web Console).
- **Governance & Standards:** `GEMINI.md` (architecture & safety rules), `AGENTS.md` + `DESIGN.md` (strict minimalist UI & design system rules), and `.agents/skills/gravitas/` (engineering reliability workflow).

---

## 3. Infrastructure & Environment Configuration

### Docker Compose (`docker/docker-compose.yml`)
- **`postgres` (`pgvector/pgvector:pg16`)**: Exposed on port `5432`, healthcheck via `pg_isready`, persistent volume `synapse_pgdata`. Pre-equipped with `pgvector` for Slice 2 similarity indexing.
- **`minio` (`minio/minio:latest`)**: S3 API on port `9000`, Web Console on port `9001`, healthcheck via `mc ready local`, persistent volume `synapse_miniodata`.

### Environment Template (`.env.example`)
- Defines all configuration keys without hardcoded secrets:
  - PostgreSQL (`POSTGRES_*`, `DATABASE_URL`)
  - MinIO/S3 (`MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`, `MINIO_BUCKET`, `MINIO_REGION`, `MINIO_SECURE`)
  - DNA Extractor (`DNA_EXTRACTOR_PROVIDER`: `mock` | `openai_compatible` | `gemini`, `LLM_API_KEY`, `LLM_MODEL`, `LLM_BASE_URL`, `LLM_TIMEOUT_SECONDS`)
  - API limits & CORS (`MAX_UPLOAD_SIZE_MB=20`, `CORS_ORIGINS`)
  - Dev multi-tenant placeholders (`DEFAULT_TENANT_ID`, `DEFAULT_USER_ID`)
  - Web client (`VITE_API_BASE_URL`)

---

## 4. Backend Features Implemented (`backend/`)

### 4.1 Configuration & Multi-Tenant Placeholder Auth
- `backend/app/core/config.py`: `Settings(BaseSettings)` with `.env` loading, `max_upload_size_bytes` property, and cached `get_settings()`.
- `backend/app/core/deps.py`:
  - `get_current_tenant_id`: reads `X-Tenant-ID` header with dev fallback (`TODO(auth)` marker for OAuth2/JWT + RBAC).
  - `get_current_user_id`: reads `X-User-ID` header with dev fallback (`TODO(auth)` marker).
  - Dependency factories (`get_storage_service`, `get_document_parser`, `get_dna_extractor`) supporting clean FastAPI `dependency_overrides` in tests.

### 4.2 Tenant-Scoped Object Storage (`backend/app/services/storage.py`)
- `sanitize_filename()`: strips POSIX/Windows directory separators and unsafe characters to block path traversal (`../../etc/passwd`).
- `build_proposal_storage_key()`: enforces strict tenant prefixing: `tenants/{tenant_id}/proposals/{proposal_id}/{safe_filename}`.
- `S3ObjectStorageService`: S3-compatible `boto3` client (works with both MinIO and AWS S3) with `ensure_bucket_exists()`, `upload_bytes()`, `download_bytes()`, `object_exists()`, and typed `StorageError`.
- `InMemoryStorageService`: deterministic in-memory fake for offline unit/API tests.

### 4.3 Pydantic v2 Schemas, ORM Models & Database Migrations
- **Schemas (`backend/app/schemas/proposal_dna.py`, `proposal.py`)**:
  - Strict `ProposalDNA` (`extra="forbid"`): `title`, `authors` (`AuthorInfo(name, identifier)`), `supervisor`, `session_or_term`, `domain`, `problem_statement`, `proposed_solution`, `research_questions`, `objectives`, `key_features`, `tech_stack`, `datasets_or_inputs`, `architecture_summary`, and `extraction_metadata` (`extractor_provider`, `extractor_model`, `schema_version`, `extracted_at`, `source_page_count`, `detected_sections`, `skipped_boilerplate_pages`, `warnings`).
  - `ProposalStatus` enum: `UPLOADED`, `PARSING`, `DNA_EXTRACTED`, `FAILED`.
  - API responses: `ProposalSummaryResponse`, `ProposalDetailResponse`, `ProposalListResponse`.
- **SQLAlchemy 2.0 ORM (`backend/app/models/proposal.py`)**:
  - `proposals` table: UUID PK, `tenant_id` (indexed), `uploaded_by`, `original_filename`, `content_type`, `file_size_bytes`, `sha256_hash` (64-char hex, indexed), `storage_key`, `status`, `error_message`, `page_count`, UTC timestamps, and composite indexes `(tenant_id, sha256_hash)` and `(tenant_id, created_at)`.
  - `proposal_dna` table: UUID PK, `proposal_id` FK (`CASCADE`, unique), `tenant_id` (indexed), `title`, `domain` (indexed), `dna_payload` (`JSON().with_variant(JSONB, "postgresql")`), provider/model/schema metadata, and composite index `(tenant_id, domain)`.
- **Alembic Migration (`backend/alembic/versions/0001_initial_proposals_and_dna.py`)**:
  - Reversible `upgrade()` and `downgrade()` creating/dropping `proposals`, `proposal_dna`, and all indexes.

### 4.4 FYP-Aware Document Ingestion & Parsing (`backend/app/services/document_parser.py`)
- `compute_sha256(data)`: deterministic SHA-256 hex digest.
- **PDF Parsing (`PyMuPDF` / `fitz`)**:
  - Guards against empty, corrupt, password-protected, 0-page, and scanned/image-only PDFs (`< 50` alphanumeric characters) with typed `DocumentParseError`.
  - Uses `page.get_text("blocks", sort=True)` for multi-column reading-order stability + best-effort table extraction (`page.find_tables()`).
  - **Academic/FYP Layout Intelligence**:
    - Isolates Page 1 cover metadata (`cover_text`) for title, student authors/IDs, supervisor, and session.
    - Detects and skips Table of Contents / List of Figures / List of Tables pages (via headers and dot-leader density) and trailing Declaration / Sign-off / Plagiarism Undertaking pages, logging skipped 1-based page numbers in `skipped_boilerplate_pages`.
    - Segments body text into canonical sections (`abstract`, `background`, `introduction`, `problem_statement`, `proposed_solution`, `research_questions`, `objectives`, `architecture`, `methodology`, `testing`, `results`, `gantt_chart`, `references`, `other`).
- **DOCX Parsing (`python-docx`)**:
  - Guards against corrupt/non-ZIP files.
  - Walks XML body children (`CT_P` paragraphs and `CT_Tbl` tables) in document order so university cover metadata tables (Student Name / Roll No / Supervisor) are preserved cleanly alongside body sections, with TOC and declaration filtering.

### 4.5 Proposal DNA Extraction (`backend/app/services/dna_extractor.py`)
- **`MockDNAExtractor` (Deterministic, Offline)**:
  - Parses title, structured authors with student IDs (e.g., `21F-1042`), supervisor, and session from `cover_text` (both line and table formats).
  - Synthesizes `proposed_solution` from a dedicated `proposed_solution` section when present, or across `abstract`, `introduction`, and `methodology` when no standalone heading exists; logs a warning in `extraction_metadata.warnings` only when relevant sections are genuinely missing or sparse.
  - Extracts `problem_statement`, `research_questions`, `objectives`, `key_features`, `datasets_or_inputs`, `architecture_summary`, curated `tech_stack`, and keyword-scored `domain`.
- **`LLMProposalDNAExtractor` (Provider-Agnostic)**:
  - Supports `openai_compatible` (`/chat/completions` JSON mode) and `gemini` (`generateContent` `application/json` mode) via `httpx`.
  - Strictly grounded prompt enforcing the `ProposalDNA` JSON schema and multi-section `proposed_solution` synthesis.
  - Strips markdown fences, validates via Pydantic v2, and performs **1 automatic schema-repair retry** before raising `DNAExtractionError`.

### 4.6 Ingestion Service & FastAPI v1 Endpoints
- **Orchestration (`backend/app/services/ingestion.py`)**:
  - Validates filename, `.pdf`/`.docx` extension (`415`), non-empty bytes (`400`), and max file size (`413`).
  - Uploads raw bytes to tenant-scoped object storage, persists `UPLOADED` → `PARSING` → `DNA_EXTRACTED` (or `FAILED` with sanitized `error_message`).
  - **Non-blocking duplicate hash tracking**: re-uploading a file with an existing `sha256_hash` in the same tenant creates a new proposal record while appending a warning note (referencing the prior proposal ID) to `extraction_metadata.warnings`.
  - Enforces strict `tenant_id` scoping on all single-record and list queries.
- **Endpoints (`backend/app/api/v1/`)**:
  - `GET /api/v1/health`: returns service status, version, and active `extractor_provider`.
  - `POST /api/v1/proposals/ingest`: multipart PDF/DOCX upload returning `201 Created` (`ProposalDetailResponse`), or `400`/`413`/`415`/`422`/`502`/`503`.
  - `GET /api/v1/proposals/{proposal_id}`: returns tenant-scoped `ProposalDetailResponse` or `404` (including across tenants).
  - `GET /api/v1/proposals`: paginated tenant-scoped list (`limit`, `offset`, optional `status` filter).

---

## 5. Frontend Features Implemented (`web/`)

### 5.1 Design System & Visual Craft (`DESIGN.md` & `AGENTS.md`)
- Minimalist Linear/Stripe/Notion aesthetic: `#FAFAFA` canvas, `#FFFFFF` panels, `1px` `#E5E7EB` hairline borders, `#111827` / `#4B5563` typography (`Inter` + `tabular-nums`), `#2563EB` primary accent, `#0F766E` / `#F0FDFA` lineage accent, muted semantic status badges, and 22 custom SVG icons under `web/src/assets/figma/`.
- Strict anti-slop rules enforced (no gradients, no emojis as icons, no nested card clutter, no out-of-scope AST/Winnowing UI).

### 5.2 Application Shell & 7-Route Navigation (`App.tsx`, `WorkspaceSidebar.tsx`, `WorkspaceUtilityBar.tsx`, `types/navigation.ts`)
- Fixed `240px` desktop sidebar + `56px` top utility bar with hash-based routing (`#/proposals`, `#/novelty`, `#/knowledge-graph`, `#/clearance`, `#/live-review`, `#/audit`, `#/settings`) and `hashchange` (Back/Forward) support.
- Responsive mobile/tablet support (`< lg`): accessible hamburger drawer with backdrop, `Escape` key dismissal, focus restoration to the menu button, and a mobile tab switcher (`Submissions` vs `DNA Inspector`).
- Live multi-tenant workspace input (`#tenant-input`) synchronized across sidebar and Settings view, scoping all API requests via `X-Tenant-ID`.

### 5.3 Live Feature Slice 1 Views (`#/proposals` & `#/settings`)
- **`ProposalUploadZone.tsx`**: Drag-and-drop & file-picker PDF/DOCX uploader with client-side extension/empty/20 MB validation, upload progress indicator, latest file SHA-256 summary, and programmatic trigger from the utility bar's `Upload Proposal` CTA.
- **`ProposalListSidebar.tsx` & `ProposalStatusBadge.tsx`**: Independently scrollable tenant submissions list with semantic status badges (`UPLOADED`, `PARSING`, `DNA_EXTRACTED`, `FAILED`) and active selection state (`aria-current`).
- **`ProposalDNAViewer.tsx`**: Independently scrollable structured DNA inspector displaying title, domain, status, SHA-256 fingerprint, academic metadata (authors + student IDs, supervisor, session), collapsible sections (expand/collapse all + section jump), Problem Statement, Proposed Solution, Architecture Summary, Research Questions, Objectives, Key Features, Tech Stack pills, Datasets/Inputs, extraction warnings, parser provenance, and one-click **Export DNA JSON** download.
- **`SettingsView.tsx` (`#/settings`)**: Synchronized `X-Tenant-ID` editor, upload policy readouts (PDF/DOCX, 20 MB, SHA-256 active), and active extractor provider/model metadata.

### 5.4 Interactive Preview Views for Upcoming Slices (Frontend UI Ready, Pending Backend Wiring)
| Route | Component | Slice Status | Interactive Preview Capabilities |
|---|---|---|---|
| `#/novelty` | `NoveltySimilarityView.tsx` | Slice 2 Preview | Dynamic threshold slider + weighted Semantic/Jaccard/AST composite score recalculation against sample matches |
| `#/knowledge-graph` | `KnowledgeGraphView.tsx` | Slice 3 Preview | Neo4j node/edge summary metrics (`Project`, `TechStack`, `Domain`), `:EVOLVED_FROM` lineage table, and UMAP cluster layout slot |
| `#/clearance` | `PitchClearanceView.tsx` | Slice 4 Preview | Interactive pitch reservation lock toggle, expiry window display, and SHA-256 QR clearance certificate preview |
| `#/live-review` | `LiveReviewView.tsx` | Slice 5 Preview | Interactive evaluator rubric weight sliders (with 100% balance check), human override audit log, and AI defense question prompts |
| `#/audit` | `AuditBenchmarksView.tsx` | Slice 6 Preview | Ingestion p50/p95 latency benchmark tiles + **live** SHA-256 verification ledger reflecting proposals loaded for the active tenant |

---

## 6. Automated Test Coverage & Verified Status

### Backend Tests (`backend/tests/` — Verified: 19/19 Passed, Ruff: 0 Errors)
| File | Tests | Coverage |
|---|---|---|
| `test_storage.py` | 4 | Path traversal sanitization, tenant key format, mocked S3/MinIO bucket init & upload/download, in-memory storage roundtrip |
| `test_document_parser.py` | 4 | SHA-256 determinism, 6-page FYP PDF parsing + TOC/declaration filtering, DOCX cover table + sections, empty/corrupt/scanned-image PDF errors |
| `test_dna_extractor.py` | 5 | `MockDNAExtractor` multi-section `proposed_solution` synthesis without false warnings, sparse-section warning check, DOCX cover table extraction, `LLMProposalDNAExtractor` 1-retry schema repair, missing API key guard |
| `test_proposals_api.py` | 6 | `/health`, PDF & DOCX ingest + detail/list, non-blocking duplicate `sha256_hash` warning, cross-tenant `404` & list isolation, `415`/`400`/`422` + `FAILED` persistence |

### Frontend Tests (`web/src/__tests__/` — Verified: 5 Files, 16/16 Passed)
| File | Tests | Coverage |
|---|---|---|
| `ProposalUploadZone.test.tsx` | 3 | Client-side extension/size validation, valid upload callback, latest file display |
| `ProposalListSidebar.test.tsx` | 3 | Status badges, `aria-current` active row, selection callback |
| `ProposalDNAViewer.test.tsx` | 4 | Empty state, full DNA field rendering, warnings, collapsible sections & export |
| `WorkspaceLayout.test.tsx` | 3 | Viewport-locked panes, mobile drawer `#tenant-input` + `Escape` close + focus restoration, section jump & mobile back action |
| `WorkspaceNavigation.test.tsx` | 3 | Switching across all 7 sidebar routes, `aria-current` & URL hash sync, `hashchange` Back/Forward, mobile drawer auto-close |

---

## 7. Complete Repository File Inventory

```text
ProjectSynapse/
├── .env.example
├── .gitignore
├── AGENTS.md
├── DESIGN.md
├── GEMINI.md
├── README.md
├── skills-lock.json
├── docs/
│   └── PROJECT_IMPLEMENTATION_SUMMARY.md
├── docker/
│   └── docker-compose.yml
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   ├── script.py.mako
│   │   └── versions/
│   │       └── 0001_initial_proposals_and_dna.py
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/
│   │   │   ├── health.py
│   │   │   └── proposals.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   └── deps.py
│   │   ├── db/
│   │   │   ├── base.py
│   │   │   └── session.py
│   │   ├── models/
│   │   │   └── proposal.py
│   │   ├── schemas/
│   │   │   ├── proposal.py
│   │   │   └── proposal_dna.py
│   │   └── services/
│   │       ├── dna_extractor.py
│   │       ├── document_parser.py
│   │       ├── ingestion.py
│   │       └── storage.py
│   └── tests/
│       ├── conftest.py
│       ├── test_dna_extractor.py
│       ├── test_document_parser.py
│       ├── test_proposals_api.py
│       └── test_storage.py
└── web/
    ├── index.html
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── tailwind.config.js
    ├── postcss.config.js
    └── src/
        ├── App.tsx
        ├── main.tsx
        ├── index.css
        ├── api/
        │   └── proposals.ts
        ├── types/
        │   ├── navigation.ts
        │   └── proposal.ts
        ├── assets/figma/          (22 SVG icons)
        ├── components/
        │   ├── ProposalDNAViewer.tsx
        │   ├── ProposalListSidebar.tsx
        │   ├── ProposalStatusBadge.tsx
        │   ├── ProposalUploadZone.tsx
        │   ├── WorkspaceSidebar.tsx
        │   ├── WorkspaceUtilityBar.tsx
        │   └── views/
        │       ├── AuditBenchmarksView.tsx
        │       ├── KnowledgeGraphView.tsx
        │       ├── LiveReviewView.tsx
        │       ├── NoveltySimilarityView.tsx
        │       ├── PitchClearanceView.tsx
        │       └── SettingsView.tsx
        └── __tests__/
            ├── ProposalDNAViewer.test.tsx
            ├── ProposalListSidebar.test.tsx
            ├── ProposalUploadZone.test.tsx
            ├── WorkspaceLayout.test.tsx
            └── WorkspaceNavigation.test.tsx
```

---

## 8. Roadmap — Remaining Planned Slices (Not Yet Wired on Backend)

1. **Auth & Security Gateway:** OAuth2/JWT authentication, real RBAC roles (Student Submitter, Supervisor, Faculty Evaluator, Tenant Admin), and API rate limiting (replacing `X-Tenant-ID` / `X-User-ID` dev placeholders).
2. **Feature Slice 2 (Multi-Factor Similarity Engine):** `pgvector` HNSW embeddings, Jaccard lexical overlap, and live `/api/v1/similarity` backend wiring for `NoveltySimilarityView`.
3. **Feature Slice 3 (Knowledge Graph & Idea Space):** Neo4j integration (`Project`, `TechStack`, `Domain`, `:EVOLVED_FROM`), interactive D3.js graph, and UMAP idea-space projection.
4. **Feature Slice 4 (Pitch Reservation & QR Clearance):** Topic reservation locking, SHA-256 PDF clearance certificates, and IP continuation signed-URL handshakes.
5. **Feature Slice 5 (AI Live Review & Active Learning):** WebSocket review sessions, AI defense question generator, and evaluator weight calibration persistence.
6. **Feature Slice 6 (Audit & Benchmarks + Mobile Client):** Real telemetry/latency aggregation and React Native / Expo mobile client (`mobile/`).
