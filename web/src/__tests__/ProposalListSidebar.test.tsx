import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProposalListSidebar } from "../components/ProposalListSidebar";
import type { ProposalSummary } from "../types/proposal";

const mockProposals: ProposalSummary[] = [
  {
    id: "p-1",
    tenant_id: "default-university",
    uploaded_by: "u-talha",
    uploaded_by_name: "Muhammad Talha",
    team_id: "t-synapse",
    team_name: "Project Synapse",
    supervisor_name: "Ma'am Asima Afzal",
    original_filename: "FYP-2026-014.pdf",
    content_type: "application/pdf",
    file_size_bytes: 20480,
    sha256_hash: "a".repeat(64),
    status: "DNA_EXTRACTED",
    error_message: null,
    page_count: 19,
    title: "Project Synapse",
    domain: "EdTech",
    created_at: "2026-12-16T09:00:00Z",
    updated_at: "2026-12-16T09:00:00Z",
  },
  {
    id: "p-2",
    tenant_id: "default-university",
    uploaded_by: "Ayesha Khan",
    original_filename: "campusflow.pdf",
    content_type: "application/pdf",
    file_size_bytes: 10240,
    sha256_hash: "b".repeat(64),
    status: "PARSING",
    error_message: null,
    page_count: 12,
    title: "CampusFlow",
    domain: null,
    created_at: "2026-12-16T08:00:00Z",
    updated_at: "2026-12-16T08:00:00Z",
  },
  {
    id: "p-3",
    tenant_id: "default-university",
    uploaded_by: "Hamza Siddiqui",
    original_filename: "urdulegal.pdf",
    content_type: "application/pdf",
    file_size_bytes: 8192,
    sha256_hash: "c".repeat(64),
    status: "FAILED",
    error_message: "Parse error",
    page_count: null,
    title: "UrduLegal Assist",
    domain: null,
    created_at: "2026-12-15T08:00:00Z",
    updated_at: "2026-12-15T08:00:00Z",
  },
];

describe("ProposalListSidebar", () => {
  it("renders loading state", () => {
    render(
      <ProposalListSidebar
        proposals={[]}
        selectedId={null}
        isLoading={true}
        onSelect={vi.fn()}
      />
    );
    expect(screen.getByText("Loading proposals...")).toBeInTheDocument();
  });

  it("renders empty state when tenant has no submissions", () => {
    render(
      <ProposalListSidebar
        proposals={[]}
        selectedId={null}
        isLoading={false}
        onSelect={vi.fn()}
      />
    );
    expect(
      screen.getByText("No proposals ingested for this tenant yet.")
    ).toBeInTheDocument();
    expect(screen.getByText("0 submissions")).toBeInTheDocument();
  });

  it("renders submissions with status badges, aria-current on selected row, and triggers onSelect", () => {
    const onSelect = vi.fn();
    render(
      <ProposalListSidebar
        proposals={mockProposals}
        selectedId="p-1"
        isLoading={false}
        onSelect={onSelect}
      />
    );

    expect(screen.getByText("3 submissions")).toBeInTheDocument();
    expect(screen.getByText("DNA Extracted")).toBeInTheDocument();
    expect(screen.getByText("Parsing")).toBeInTheDocument();
    expect(screen.getByText("Failed")).toBeInTheDocument();
    expect(
      screen.getByText(/Uploaded by Muhammad Talha · Project Synapse/i)
    ).toBeInTheDocument();

    const selectedButton = screen.getByRole("button", {
      name: /Project Synapse/i,
    });
    expect(selectedButton).toHaveAttribute("aria-current", "true");

    const secondButton = screen.getByRole("button", { name: /CampusFlow/i });
    expect(secondButton).not.toHaveAttribute("aria-current");

    fireEvent.click(secondButton);
    expect(onSelect).toHaveBeenCalledWith("p-2");
  });
});
