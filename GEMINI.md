# GEMINI.md — Proposal Intelligence & Novelty Analysis Platform

## 1. Project Overview & Execution Model
- Multi-tenant proposal intelligence and novelty analysis platform built by a 3-person development team across a ~7 to 7.5 month (32-week) iterative Agile schedule.
- Follow **vertical-slice, feature-by-feature** delivery (walking skeleton -> MVP slices -> knowledge graph & lineage -> advanced modules -> testing & pilot validation) rather than building isolated layers all at once.
- Always produce a clear plan and list of affected files before making broad edits; verify changes with tests and checks before marking a task complete.

## 2. Target Architecture & Stack
- **Web Client:** React, Vite, Tailwind CSS, D3.js (drag-and-drop upload, diagnostic reports, D3.js knowledge graph visualizer, UMAP idea-space map, audit portal)[cite: 1].
- **Mobile Client:** React Native, Expo (camera QR scanner, push notifications, AI defense assistant, pitch reservation)[cite: 1].
- **API Gateway & Security:** FastAPI microservice gateway (OAuth2/JWT auth, multi-tenant router, RBAC, rate limiter, WebSocket manager)[cite: 1].
- **Core Intelligence & Business Logic:**
  1. Document Ingestion Engine (`PyMuPDF`)
  2. Proposal DNA Extractor (`LLM`, `Pydantic`)
  3. Multi-Factor Similarity Engine (`pgvector`, HNSW, Jaccard, AST)
  4. Pitch Reservation & QR Clearance (`SHA-256`, PDF)
  5. IP Continuation & Asset Handshake (Signed URL)
  6. Active Learning & Audit Loop (Human Weights)
  7. AI Live Review & Question Generator
  8. Structural Code AST Analyzer (Winnowing, Rabin-Karp)[cite: 1]
- **Persistence Layer:**
  - `PostgreSQL` + `pgvector` (metadata, Proposal DNA, multi-tenant isolation, HNSW vector indexes)[cite: 1]
  - `Neo4j` (nodes: `Project`, `TechStack`, `Domain`; directed relationships such as `:EVOLVED_FROM`)[cite: 1]
  - `MinIO` / S3-compatible object storage (raw PDFs/DOCX, source archives, QR clearance certificates)[cite: 1]

## 3. Repository Conventions & Boundaries
- Keep route handlers thin and delegate business/orchestration logic to service modules; validate external inputs and structured outputs with `Pydantic` schemas.
- Enforce multi-tenant isolation (`tenant_id` / workspace scoping) on database queries, object storage keys, and API responses.
- Keep `backend/`, `web/`, `mobile/`, and `docker/` cleanly separated so teammates can work in parallel with minimal cross-folder churn.
- Add subdirectory `GEMINI.md` files inside `backend/`, `web/`, or `mobile/` when package-specific conventions diverge from the root.

## 4. Safety, Secrets & Environment Rules
- Never print, expose, or commit `.env` files, API keys, JWT secrets, or database/storage credentials.
- Use `.env.example` templates and environment configuration rather than hardcoding secrets or connection strings.
- Require explicit confirmation before destructive actions (deleting files/volumes, dropping database tables/indexes, resetting migrations, or modifying auth/deployment configs).
- Support offline/deterministic mock modes in unit tests so tests do not require live external LLM API calls to pass.

## 5. Verification & Definition of Done
- Before finishing a slice or fix, run the relevant test suites (`pytest` for backend, frontend test/build/typecheck scripts as configured) and inspect diagnostics/diffs.
- Never claim a feature or test passes unless executed and observed in the current session.
- Update documentation (`README.md`, `docs/`, or `GEMINI.md`) when architecture, commands, or setup steps change.