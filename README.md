# ProjectSynapse — Proposal Intelligence & Novelty Analysis Platform

Multi-tenant proposal intelligence and novelty analysis platform designed for academic Final Year Project (FYP) proposals and generalizable project evaluation workflows.

## Feature Slice 1: Document Ingestion & Proposal DNA Extraction (MVP Core)

### Architecture Overview
- **Backend (`backend/`)**: Python 3.10+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, Alembic, `PyMuPDF` (`fitz`), `python-docx`, and S3-compatible `boto3` storage client.
- **Web Portal (`web/`)**: React 18, Vite, TypeScript, Tailwind CSS (drag-and-drop PDF/DOCX upload, tenant workspace switcher, proposal history sidebar, and structured Proposal DNA viewer).
- **Infrastructure (`docker/`)**: Docker Compose provisioning `pgvector/pgvector:pg16` (PostgreSQL) and `minio/minio` (S3-compatible object storage).

### Key Capabilities Implemented
- **Tenant-Scoped Object Storage**: Raw uploads stored at `tenants/{tenant_id}/proposals/{proposal_id}/{safe_filename}` with path-traversal sanitization and automatic bucket initialization.
- **FYP-Aware Document Parsing**: Page-aware `PyMuPDF` and ordered `python-docx` parsing that preserves cover metadata (title, student authors/IDs, supervisor, session) and numbered sections while filtering Table of Contents dot-leaders and trailing declaration/sign-off boilerplate.
- **Proposal DNA Extraction**:
  - `MockDNAExtractor`: Deterministic offline extractor synthesizing `proposed_solution` across Abstract, Introduction, and Methodology when no standalone heading exists.
  - `LLMProposalDNAExtractor`: Provider-agnostic (`openai_compatible`, `groq`, and `gemini`) structured JSON extractor enforcing the strict Pydantic v2 `ProposalDNA` schema with automatic validation-error retry.
- **Non-Blocking Duplicate Hash Tracking**: Re-uploading a proposal with an existing `sha256_hash` in the same tenant creates a new proposal record while logging a non-blocking warning in `extraction_metadata.warnings`.
- **Multi-Tenant Isolation**: Every API query filters explicitly by `tenant_id` resolved from verified Bearer JWT + `workspace_memberships` records.

## Auth & Security Gateway (OAuth2/JWT, Multi-Tenant Workspaces & RBAC)

- **Authentication (`/api/v1/auth`)**: `register` (12+ char password, `student_submitter` / `supervisor` / `faculty_evaluator`), `login`, `refresh` (opaque SHA-256 hashed rotating tokens with family-wide replay revocation), `logout`, `password-reset/request` & `password-reset/confirm`, and `me`. Protected by a sliding-window rate limiter (`429 Too Many Requests`).
- **Workspaces & RBAC (`/api/v1/workspaces`)**: Canonical roles (`student_submitter`, `supervisor`, `faculty_evaluator`, `tenant_admin`), workspace listing with live proposal counts, workspace switching (workspace-scoped JWT), canonical 5-row Role Permissions Matrix (`GET /api/v1/workspaces/current/rbac`), and `tenant_admin`-only configuration persistence (`PATCH /api/v1/workspaces/current/settings`, defaulting to `50 MB` max upload and `15%` min similarity).
- **Web Portal Auth & RBAC UI**: Figma-grounded Sign In, Create Account, Reset Password (request + confirmation + `#/reset-password?token=...`), Choose a Workspace, 2-column Tenant & RBAC Settings, single-flight refresh-on-401, and role-gated actions.
- **Dev-Header Fallback**: `ALLOW_DEV_HEADER_AUTH` defaults to `false` and is only honored when both `APP_ENV=development` and `ALLOW_DEV_HEADER_AUTH=true`.

---

## Local Development Setup

### 1. Environment Configuration
Copy `.env.example` to `.env` at the repository root and customize values if needed:
```powershell
Copy-Item .env.example .env
```

### 2. Start PostgreSQL & MinIO
```powershell
docker compose --env-file .env -f docker/docker-compose.yml up -d
```
- PostgreSQL: `localhost:5432` (or `POSTGRES_PORT` from `.env`)
- MinIO S3 API: `http://localhost:9000`
- MinIO Console: `http://localhost:9001`

### 3. Run the Backend API
```powershell
python -m venv backend\.venv
backend\.venv\Scripts\pip.exe install -e "backend[dev]"
Set-Location backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
Open interactive API docs at `http://localhost:8000/docs`.

### 4. Run the React Web Portal
```powershell
Set-Location web
npm install
npm run dev
```
Open `http://localhost:5173`.

---

## Running Automated Tests & Checks

### Backend (`pytest` & `ruff`)
```powershell
Set-Location backend
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check app tests
```

### Frontend (`typecheck`, `vitest`, `build`)
```powershell
Set-Location web
npm run typecheck
npm test -- --run
npm run build
```
