import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CalibrationPanel } from "../components/CalibrationPanel";
import { NoveltySimilarityView } from "../components/views/NoveltySimilarityView";

const mockUseAuth = vi.fn();

vi.mock("../context/AuthContext", () => ({
  useAuth: () => mockUseAuth(),
}));

const mockFetchProposalSimilarity = vi.fn();
const mockRunProposalSimilarity = vi.fn();
const mockUpdateMatchVerdict = vi.fn();
const mockFetchCalibrationConfig = vi.fn();
const mockUpdateCalibrationDraft = vi.fn();
const mockApplyCalibrationWeights = vi.fn();

vi.mock("../api/similarity", () => ({
  fetchProposalSimilarity: (...args: unknown[]) =>
    mockFetchProposalSimilarity(...args),
  runProposalSimilarity: (...args: unknown[]) =>
    mockRunProposalSimilarity(...args),
  updateMatchVerdict: (...args: unknown[]) => mockUpdateMatchVerdict(...args),
  fetchCalibrationConfig: (...args: unknown[]) =>
    mockFetchCalibrationConfig(...args),
  updateCalibrationDraft: (...args: unknown[]) =>
    mockUpdateCalibrationDraft(...args),
  applyCalibrationWeights: (...args: unknown[]) =>
    mockApplyCalibrationWeights(...args),
}));

const SAMPLE_REPORT = {
  proposal_id: "prop-1",
  proposal_title: "Project Synapse",
  proposal_domain: "Natural Language Processing",
  uploaded_by_name: "Muhammad Talha",
  team_id: "t-synapse",
  team_name: "Project Synapse",
  supervisor_name: "Ma'am Asima Afzal",
  status: "completed" as const,
  run_id: "run-1",
  calibration_version: 1,
  min_similarity_score_pct: 15,
  overall_novelty_score: 71.6,
  max_archive_overlap: 28.4,
  max_semantic_score: 0.31,
  max_arch_stack_overlap: 22.0,
  candidate_count: 4,
  is_stale: false,
  created_at: "2026-12-29T00:00:00Z",
  matches: [
    {
      id: "match-1",
      run_id: "run-1",
      source_proposal_id: "prop-1",
      target_proposal_id: "prop-archive-1",
      target_title: "Smart Thesis Repository",
      target_domain: "Natural Language Processing",
      target_cohort: "2024",
      target_code: "FYP-2024-089",
      composite_score: 0.284,
      semantic_score: 0.31,
      problem_score: 0.27,
      architecture_score: 0.22,
      tech_stack_score: 0.6,
      graph_lineage_score: 0.0,
      assessment: "evolved_lineage" as const,
      verdict_note: null,
      decided_by_user_id: null,
      decided_by_name: null,
      decided_at: null,
      calibration_version: 1,
      snippets: {
        source_problem_excerpt:
          "FYP proposals are reviewed across disconnected archives.",
        target_problem_excerpt:
          "Past theses are stored across disconnected archives.",
        source_solution_excerpt:
          "Combine semantic retrieval with Proposal DNA.",
        target_solution_excerpt:
          "Use semantic retrieval to recommend related theses.",
        shared_phrases: ["disconnected archives", "semantic retrieval"],
      },
    },
  ],
};

const SAMPLE_CALIBRATION = {
  workspace_id: "ws-1",
  active_weights: {
    semantic: 0.4,
    problem: 0.3,
    architecture: 0.3,
    tech_stack: 0.0,
    graph_lineage: 0.0,
  },
  draft_weights: {
    semantic: 0.4,
    problem: 0.3,
    architecture: 0.3,
    tech_stack: 0.0,
    graph_lineage: 0.0,
  },
  version: 1,
  replay_pending: false,
  graph_lineage_locked: true,
  graph_lineage_note: "Pending Neo4j (Slice 3)",
  tech_stack_note: "Separate normalized Jaccard factor",
  flagged_count_current: 2,
  flagged_count_draft_estimate: 2,
  updated_at: "2026-12-29T00:00:00Z",
};

describe("NoveltySimilarityView & CalibrationPanel (Feature Slice 2)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockFetchProposalSimilarity.mockResolvedValue(SAMPLE_REPORT);
    mockFetchCalibrationConfig.mockResolvedValue(SAMPLE_CALIBRATION);
  });

  it("renders live KPIs, ranked matches, and hides verdict controls for Student Submitter", async () => {
    mockUseAuth.mockReturnValue({
      activeWorkspace: {
        id: "ws-1",
        slug: "default-university",
        name: "Computer Science · FYP Workspace",
        role: "student_submitter",
        min_similarity_score_pct: 15,
      },
    });

    render(
      <NoveltySimilarityView
        selectedProposal={null}
        proposals={[
          {
            id: "prop-1",
            tenant_id: "default-university",
            uploaded_by: "u-1",
            original_filename: "FYP-2026-014_Project_Synapse.pdf",
            content_type: "application/pdf",
            file_size_bytes: 1024,
            sha256_hash: "abc",
            status: "DNA_EXTRACTED",
            error_message: null,
            page_count: 10,
            title: "Project Synapse",
            domain: "NLP",
            created_at: "2026-12-29T00:00:00Z",
            updated_at: "2026-12-29T00:00:00Z",
          },
        ]}
      />
    );

    expect(await screen.findByText("Novelty self-check")).toBeInTheDocument();
    expect(screen.getByTestId("similarity-shared-attribution")).toHaveTextContent(
      "Uploaded by Muhammad Talha · Project Synapse · Supervisor: Ma'am Asima Afzal"
    );
    expect(screen.getByText("71.6%")).toBeInTheDocument();
    expect(screen.getByText("Smart Thesis Repository")).toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Mark as Valid Evolution/i })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: /Edit Tenant Threshold/i })
    ).not.toBeInTheDocument();
  });

  it("shows verdict actions and Edit Tenant Threshold for Tenant Admin and persists verdict", async () => {
    mockUseAuth.mockReturnValue({
      activeWorkspace: {
        id: "ws-1",
        slug: "default-university",
        name: "Computer Science · FYP Workspace",
        role: "tenant_admin",
        min_similarity_score_pct: 15,
      },
    });
    mockUpdateMatchVerdict.mockResolvedValue({
      ...SAMPLE_REPORT.matches[0],
      assessment: "duplicate_overlap",
      decided_by_name: "Ma'am Zobia Zafar",
    });

    const onNavigate = vi.fn();
    render(
      <NoveltySimilarityView
        selectedProposal={null}
        proposals={[
          {
            id: "prop-1",
            tenant_id: "default-university",
            uploaded_by: "u-1",
            original_filename: "FYP-2026-014_Project_Synapse.pdf",
            content_type: "application/pdf",
            file_size_bytes: 1024,
            sha256_hash: "abc",
            status: "DNA_EXTRACTED",
            error_message: null,
            page_count: 10,
            title: "Project Synapse",
            domain: "NLP",
            created_at: "2026-12-29T00:00:00Z",
            updated_at: "2026-12-29T00:00:00Z",
          },
        ]}
        onNavigate={onNavigate}
      />
    );

    const flagBtn = await screen.findByRole("button", {
      name: /Flag Duplicate Overlap/i,
    });
    expect(
      screen.getByRole("button", { name: /Edit Tenant Threshold/i })
    ).toBeInTheDocument();

    fireEvent.click(flagBtn);
    expect(await screen.findByText(/Saved verdict/i)).toBeInTheDocument();
    expect(mockUpdateMatchVerdict).toHaveBeenCalledWith("match-1", {
      assessment: "duplicate_overlap",
      verdict_note: undefined,
    });
  });

  it("validates 100% calibration total, locks Graph Lineage, and handles Replay pending -> Apply", async () => {
    mockUpdateCalibrationDraft.mockResolvedValue({
      ...SAMPLE_CALIBRATION,
      draft_weights: {
        semantic: 0.35,
        problem: 0.25,
        architecture: 0.25,
        tech_stack: 0.15,
        graph_lineage: 0.0,
      },
      replay_pending: true,
    });
    mockApplyCalibrationWeights.mockResolvedValue({
      config: {
        ...SAMPLE_CALIBRATION,
        active_weights: {
          semantic: 0.35,
          problem: 0.25,
          architecture: 0.25,
          tech_stack: 0.15,
          graph_lineage: 0.0,
        },
        draft_weights: {
          semantic: 0.35,
          problem: 0.25,
          architecture: 0.25,
          tech_stack: 0.15,
          graph_lineage: 0.0,
        },
        version: 2,
        replay_pending: false,
      },
      replayed_proposals: 5,
    });

    const onApplied = vi.fn();
    render(<CalibrationPanel canEdit={true} onApplied={onApplied} />);

    expect(
      await screen.findByText(/Pending Neo4j \(Slice 3\)/i)
    ).toBeInTheDocument();
    const graphInput = screen.getByLabelText("Graph Lineage percentage");
    expect(graphInput).toBeDisabled();

    // Change Semantic from 40 -> 50 (total becomes 110% -> invalid)
    const semanticInput = screen.getByLabelText(
      "Semantic Embeddings percentage"
    );
    fireEvent.change(semanticInput, { target: { value: "50" } });
    expect(
      screen.getByText(/Calibration weights must sum to exactly 100%/i)
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Save Draft/i })).toBeDisabled();

    // Adjust back to valid 35/25/25/15/0 = 100%
    fireEvent.change(semanticInput, { target: { value: "35" } });
    fireEvent.change(
      screen.getByLabelText("Problem/Solution Overlap percentage"),
      { target: { value: "25" } }
    );
    fireEvent.change(screen.getByLabelText("Architecture percentage"), {
      target: { value: "25" },
    });
    fireEvent.change(screen.getByLabelText("Tech Stack percentage"), {
      target: { value: "15" },
    });

    fireEvent.click(screen.getByRole("button", { name: /Save Draft/i }));
    expect(await screen.findByText("Replay pending")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Apply Calibrated Weights/i })
    );
    expect(
      await screen.findByText(/Applied calibration v2 and replayed 5 proposal/i)
    ).toBeInTheDocument();
    expect(onApplied).toHaveBeenCalledWith(5);
  });

  it("displays Auto-updated after new submission indicator and timestamp when auto_refreshed is true", async () => {
    mockFetchProposalSimilarity.mockResolvedValue({
      ...SAMPLE_REPORT,
      auto_refreshed: true,
      updated_at: "2026-12-29T18:45:00Z",
    });

    render(
      <NoveltySimilarityView
        selectedProposal={null}
        proposals={[
          {
            id: "prop-1",
            tenant_id: "default-university",
            uploaded_by: "u-1",
            original_filename: "synapse.pdf",
            content_type: "application/pdf",
            file_size_bytes: 1024,
            sha256_hash: "abc",
            status: "DNA_EXTRACTED",
            error_message: null,
            page_count: 10,
            title: "Project Synapse",
            domain: "Natural Language Processing",
            created_at: "2026-12-29T00:00:00Z",
            updated_at: "2026-12-29T18:45:00Z",
          },
        ]}
      />
    );

    expect(
      await screen.findByText(/Auto-updated after new submission/i)
    ).toBeInTheDocument();
    expect(screen.getByTestId("similarity-freshness-bar")).toHaveTextContent(
      /Updated /i
    );
  });
});
