import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ProposalDNAViewer } from "../components/ProposalDNAViewer";
import type { ProposalDetail } from "../types/proposal";

const sampleProposal: ProposalDetail = {
  id: "prop-1",
  tenant_id: "default-university",
  uploaded_by: "dev-user",
  original_filename: "fyp_proposal.pdf",
  content_type: "application/pdf",
  file_size_bytes: 12400,
  sha256_hash: "a".repeat(64),
  storage_key: "tenants/default-university/proposals/prop-1/fyp_proposal.pdf",
  status: "DNA_EXTRACTED",
  error_message: null,
  page_count: 6,
  title: "Synapse Proposal Intelligence Platform",
  domain: "Education Technology (EdTech)",
  created_at: "2026-12-12T06:00:00Z",
  updated_at: "2026-12-12T06:00:00Z",
  dna: {
    title: "Synapse Proposal Intelligence Platform",
    authors: [{ name: "Ayesha Khan", identifier: "21F-1042" }],
    supervisor: "Dr. Tariq Mahmood",
    session_or_term: "2022-2026",
    domain: "Education Technology (EdTech)",
    problem_statement: "Manual proposal screening is slow and error-prone.",
    proposed_solution:
      "Multi-tenant ingestion and structured Proposal DNA extraction pipeline.",
    research_questions: ["How accurately can Proposal DNA be extracted?"],
    objectives: ["Build tenant-scoped PDF/DOCX ingestion."],
    key_features: ["Tenant-scoped object storage"],
    tech_stack: ["FastAPI", "React", "PostgreSQL"],
    datasets_or_inputs: ["120 anonymized FYP proposals"],
    architecture_summary: "FastAPI + PyMuPDF + PostgreSQL + MinIO.",
    extraction_metadata: {
      extractor_provider: "mock",
      extractor_model: "deterministic-heuristic-v1",
      schema_version: "1.0",
      extracted_at: "2026-12-12T06:00:00Z",
      source_page_count: 6,
      detected_sections: ["abstract", "problem_statement", "methodology"],
      skipped_boilerplate_pages: [2, 6],
      warnings: ["Duplicate content hash detected within tenant."],
    },
  },
};

describe("ProposalDNAViewer", () => {
  it("renders empty placeholder when no proposal is selected", () => {
    render(<ProposalDNAViewer proposal={null} />);
    expect(screen.getByText("No Proposal Selected")).toBeInTheDocument();
  });

  it("renders extracted Proposal DNA fields, authors, tech stack, and warnings", () => {
    render(<ProposalDNAViewer proposal={sampleProposal} />);

    expect(
      screen.getByText("Synapse Proposal Intelligence Platform")
    ).toBeInTheDocument();
    expect(screen.getByText("Ayesha Khan")).toBeInTheDocument();
    expect(screen.getByText("(21F-1042)")).toBeInTheDocument();
    expect(screen.getByText("Dr. Tariq Mahmood")).toBeInTheDocument();
    expect(
      screen.getByText("Manual proposal screening is slow and error-prone.")
    ).toBeInTheDocument();
    expect(screen.getByText("FastAPI")).toBeInTheDocument();
    expect(
      screen.getByText("Duplicate content hash detected within tenant.")
    ).toBeInTheDocument();
  });

  it("renders failure alert when proposal status is FAILED", () => {
    render(
      <ProposalDNAViewer
        proposal={{
          ...sampleProposal,
          status: "FAILED",
          dna: null,
          error_message: "Corrupted PDF stream.",
        }}
      />
    );

    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Ingestion Failed");
    expect(alert).toHaveTextContent("Corrupted PDF stream.");
  });

  it("renders status badge cleanly when proposal is still PARSING without DNA", () => {
    render(
      <ProposalDNAViewer
        proposal={{
          ...sampleProposal,
          status: "PARSING",
          dna: null,
        }}
      />
    );

    expect(
      screen.getByRole("heading", { level: 1, name: "fyp_proposal.pdf" })
    ).toBeInTheDocument();
    expect(screen.getByText("Parsing")).toBeInTheDocument();
  });
});
