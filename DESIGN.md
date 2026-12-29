# Project Synapse — Design System (`DESIGN.md`)

## 1. Aesthetic Direction
Minimalist, high-craft enterprise tooling inspired by Linear, Stripe, and Notion.
Quiet surfaces, hairline borders, generous whitespace, and clear typographic hierarchy.

### Strict Anti-Slop Rules
- NO gradients, neon glows, glassmorphism, or heavy drop shadows.
- NO wrapping every individual field or metric inside nested bordered cards—use 1px hairline dividers (`border-gray-200`) and whitespace instead.
- NO emojis as UI icons; use `lucide-react` with `1.5px` stroke width (`strokeWidth={1.5}`).
- NO placeholder text (`lorem ipsum`).
- NO institutional header text ("University of South Asia") or session/department footer lines ("Session 2023–2027").

## 2. Color Tokens
- **Canvas Background:** `#FAFAFA`
- **Primary Surface (Panels / Drawers / Tables):** `#FFFFFF`
- **Hairline Border / Divider:** `#E5E7EB` (`1px solid`)
- **Primary Ink:** `#111827`
- **Secondary Ink:** `#4B5563`
- **Primary Accent (CTAs, active tabs, primary focus):** `#2563EB`
- **Secondary Accent (Lineage, `:EVOLVED_FROM`, "Evolved Lineage" badges, analytical highlights):**
  - Ink / Stroke: `#0F766E`
  - Soft Surface Tint: `#F0FDFA`
  - Subtle Border: `#99F6E4`
- **Semantic Status:** Muted emerald (verified/cleared), muted amber (warning/review needed), muted red (blocked/overlap flag).

## 3. Typography & Spacing
- **Font Family:** `Inter`
- **Numeric Data:** Always use `tabular-nums` for scores, IDs, dates, percentages, latencies, and weights.
- **Grid:** Strict `4px / 8px` spacing scale.
- **Desktop Target:** `1440×900` baseline with responsive collapse for narrower viewports.

## 4. Shell & Navigation Lock (Web)
- **Left Sidebar Width:** `240px` fixed, `#FAFAFA` surface, `1px` right border `#E5E7EB`.
- **Role-Filtered Sidebar Items (aligned with Figma `FINAL RBAC DESIGNS — 34 CANONICAL SCREENS`):**
  1. `Home` (all roles — Student Team & Roster, Supervisor Assigned Queue, Convener/Evaluator Overview, Admin Governance Overview)
  2. `Proposals` (all roles — scoped per RBAC; upload zone gated by team + supervisor assignment)
  3. `Novelty & Similarity` (all roles)
  4. `Knowledge Graph & Idea Space` (all roles)
  5. `Pitch & IP Clearance` (all roles)
  6. `Live Review & Calibration` (Supervisor, Faculty Evaluator, Tenant Admin)
  7. `Audit & Benchmarks` (Faculty Evaluator, Tenant Admin)
  8. `Governance` (Faculty Evaluator — editable when `is_convener=true`, read-only otherwise — and Tenant Admin)
  9. `Staff Provisioning` (Tenant Admin only)
  10. `Settings` (Tenant Admin only; unauthorized deep links render `403 · Access Restricted`)
- **Top Utility Bar:** `56px` height, `1px` bottom border `#E5E7EB`.

## 5. Canonical Roles & Sample Entities
- **Student Submitter (Active Team):** Muhammad Talha (Lead), Ahmad Yaqoob, Muhammad Yousaf — Team `Project Synapse`
- **Student Submitter (Awaiting Supervisor):** Sara Malik (Lead), Bilal Ahmed — Team `ClinicAtlas`
- **Student Submitter (Forming):** Hamza Raza (Lead) — Team `AccessPath`
- **Supervisor:** Ma'am Asima Afzal, Dr. Sana Mir
- **Faculty Evaluator (Convener, `is_convener = true`):** Dr. Hira Nadeem
- **Faculty Evaluator (Read-Only):** Touseef Javaid
- **Tenant Admin:** Ma'am Zobia Zafar
- **Active Proposal ID:** `FYP-2026-014` / `SYN-2026-014` (Project Synapse)
- **Prior Lineage ID:** `FYP-2024-089` (Smart Thesis Repository)

## 6. Out-of-Scope Elements (Do Not Implement)
- Do NOT include `Structural Code AST Analyzer`, `Winnowing / Rabin-Karp`, or `.zip` code-diff views anywhere in the UI.
- Do NOT include standalone "Research Grants Sandbox" workspace cards.
