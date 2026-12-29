import { useRef, useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { ProposalDNAViewer } from "../components/ProposalDNAViewer";
import { ProposalListSidebar } from "../components/ProposalListSidebar";
import { WorkspaceSidebar } from "../components/WorkspaceSidebar";
import { WorkspaceUtilityBar } from "../components/WorkspaceUtilityBar";
import type { ProposalDetail, ProposalSummary } from "../types/proposal";

function DrawerHarness() {
  const [isOpen, setIsOpen] = useState(false);
  const [switched, setSwitched] = useState(false);
  const menuButtonRef = useRef<HTMLButtonElement>(null);

  return (
    <div>
      <WorkspaceSidebar
        workspaceName={
          switched ? "Software Engineering" : "Computer Science · FYP Workspace"
        }
        onOpenWorkspaceSelector={() => setSwitched(true)}
        activeUserLabel="Muhammad Talha"
        activeRoleLabel="Student Submitter"
        activeRole="student_submitter"
        onSignOut={vi.fn()}
        activeRoute="proposals"
        onSelectRoute={vi.fn()}
        isOpen={isOpen}
        onClose={() => setIsOpen(false)}
        onRestoreFocus={() => menuButtonRef.current?.focus()}
      />
      <WorkspaceUtilityBar
        activeRoute="proposals"
        activeProposalLabel="Project Synapse"
        activeUserLabel="Muhammad Talha"
        canExportDna={true}
        canSubmitProposals={true}
        isUploading={false}
        onExportDna={vi.fn()}
        onTriggerUpload={vi.fn()}
        onReturnToProposals={vi.fn()}
        onSignOut={vi.fn()}
        isDrawerOpen={isOpen}
        onOpenDrawer={() => setIsOpen(true)}
        menuButtonRef={menuButtonRef}
      />
    </div>
  );
}

const sampleDetail: ProposalDetail = {
  id: "prop-1",
  tenant_id: "default-university",
  uploaded_by: "Muhammad Talha",
  original_filename: "FYP-2026-014.pdf",
  content_type: "application/pdf",
  file_size_bytes: 18432,
  sha256_hash: "a".repeat(64),
  storage_key: "tenants/default-university/proposals/prop-1/FYP-2026-014.pdf",
  status: "DNA_EXTRACTED",
  error_message: null,
  page_count: 19,
  title: "Project Synapse",
  domain: "Education Technology",
  created_at: "2026-12-16T09:00:00Z",
  updated_at: "2026-12-16T09:00:00Z",
  dna: {
    title: "Project Synapse",
    authors: [{ name: "Muhammad Talha", identifier: "22F-1001" }],
    supervisor: "Ma'am Asima Afzal",
    session_or_term: "Fall 2026",
    domain: "Education Technology",
    problem_statement: "Proposals are reviewed across disconnected archives.",
    proposed_solution: "Extract Proposal DNA and rank semantic similarity.",
    research_questions: ["How accurately can Proposal DNA be extracted?"],
    objectives: ["Normalize PDF and DOCX proposals."],
    key_features: ["Section-aware extraction"],
    tech_stack: ["FastAPI", "PostgreSQL", "React"],
    datasets_or_inputs: ["Department FYP archives"],
    architecture_summary: "FastAPI + PostgreSQL + pgvector + React.",
    extraction_metadata: {
      extractor_provider: "mock",
      extractor_model: "deterministic-v1",
      schema_version: "1.0",
      extracted_at: "2026-12-16T09:00:00Z",
      source_page_count: 19,
      detected_sections: ["problem_statement", "methodology"],
      skipped_boilerplate_pages: [2, 19],
      warnings: [],
    },
  },
};

describe("WorkspaceLayout (viewport-locked drawer & scroll panes)", () => {
  it("opens mobile drawer with Workspace Switcher, closes on Escape, and restores focus to hamburger button", () => {
    render(<DrawerHarness />);

    const menuButton = screen.getByRole("button", {
      name: "Open workspace navigation",
    });
    expect(menuButton).toHaveAttribute("aria-expanded", "false");
    expect(menuButton).toHaveAttribute("aria-controls", "workspace-drawer");

    fireEvent.click(menuButton);
    expect(menuButton).toHaveAttribute("aria-expanded", "true");
    expect(
      screen.getByRole("dialog", { name: "Workspace navigation" })
    ).toBeInTheDocument();

    expect(
      screen.getByRole("button", { name: "Switch workspace" })
    ).toHaveTextContent("Computer Science · FYP Workspace");

    fireEvent.keyDown(document, { key: "Escape" });
    expect(menuButton).toHaveAttribute("aria-expanded", "false");
    expect(document.activeElement).toBe(menuButton);
  });

  it("renders all tenant proposals inside an independently scrollable list without truncation", () => {
    const manyProposals: ProposalSummary[] = Array.from(
      { length: 25 },
      (_, index) => ({
        id: `p-${index + 1}`,
        tenant_id: "default-university",
        uploaded_by: `Student ${index + 1}`,
        original_filename: `proposal-${index + 1}.pdf`,
        content_type: "application/pdf",
        file_size_bytes: 10240,
        sha256_hash: `${index}`.padEnd(64, "0"),
        status: "DNA_EXTRACTED",
        error_message: null,
        page_count: 10,
        title: `Proposal Item ${index + 1}`,
        domain: "CS",
        created_at: "2026-12-16T09:00:00Z",
        updated_at: "2026-12-16T09:00:00Z",
      })
    );

    render(
      <ProposalListSidebar
        proposals={manyProposals}
        selectedId="p-1"
        isLoading={false}
        onSelect={vi.fn()}
      />
    );

    const scrollContainer = screen.getByTestId("proposal-list-scroll");
    expect(scrollContainer.className).toContain("overflow-y-auto");
    expect(screen.getByText("25 submissions")).toBeInTheDocument();
    expect(screen.getByText("Proposal Item 1")).toBeInTheDocument();
    expect(screen.getByText("Proposal Item 25")).toBeInTheDocument();
  });

  it("renders independent DNA scroll pane, collapse/expand all, section jump expansion, export, and mobile back action", () => {
    const onExportDna = vi.fn();
    const onBackToList = vi.fn();
    const scrollIntoViewMock = vi.fn();
    Element.prototype.scrollIntoView = scrollIntoViewMock;

    render(
      <ProposalDNAViewer
        proposal={sampleDetail}
        onExportDna={onExportDna}
        onBackToList={onBackToList}
      />
    );

    const dnaScroll = screen.getByTestId("dna-inspector-scroll");
    expect(dnaScroll.className).toContain("overflow-y-auto");

    fireEvent.click(screen.getByRole("button", { name: "Export DNA JSON" }));
    expect(onExportDna).toHaveBeenCalledTimes(1);

    fireEvent.click(
      screen.getByRole("button", { name: "Back to submissions" })
    );
    expect(onBackToList).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByRole("button", { name: "Collapse all" }));
    expect(
      screen.queryByText("Proposals are reviewed across disconnected archives.")
    ).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Problem" }));
    expect(
      screen.getByText("Proposals are reviewed across disconnected archives.")
    ).toBeInTheDocument();
  });
});
