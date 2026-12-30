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
      factor_scores: {
        semantic: 0.31,
        problem_statement: 0.28,
        proposed_solution: 0.26,
        objectives: 0.42,
        research_questions: null,
        key_features: 0.35,
        architecture: 0.22,
        tech_stack: 0.6,
        datasets_inputs: null,
        graph_lineage: null,
      },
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
    semantic: 0.2,
    problem_statement: 0.15,
    proposed_solution: 0.15,
    objectives: 0.1,
    research_questions: 0.05,
    key_features: 0.1,
    architecture: 0.1,
    tech_stack: 0.1,
    datasets_inputs: 0.05,
    graph_lineage: 0.0,
  },
  draft_weights: {
    semantic: 0.2,
    problem_statement: 0.15,
    proposed_solution: 0.15,
    objectives: 0.1,
    research_questions: 0.05,
    key_features: 0.1,
    architecture: 0.1,
    tech_stack: 0.1,
    datasets_inputs: 0.05,
    graph_lineage: 0.0,
  },
  version: 1,
  replay_pending: false,
  graph_lineage_locked: true,
  graph_lineage_note: "Neo4j disabled (NEO4J_ENABLED=false)",
  tech_stack_note: "Normalized Jaccard set overlap",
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
    const updatedWeights = {
      semantic: 0.25,
      problem_statement: 0.15,
      proposed_solution: 0.1,
      objectives: 0.1,
      research_questions: 0.05,
      key_features: 0.1,
      architecture: 0.1,
      tech_stack: 0.1,
      datasets_inputs: 0.05,
      graph_lineage: 0.0,
    };
    mockUpdateCalibrationDraft.mockResolvedValue({
      ...SAMPLE_CALIBRATION,
      draft_weights: updatedWeights,
      replay_pending: true,
    });
    mockApplyCalibrationWeights.mockResolvedValue({
      config: {
        ...SAMPLE_CALIBRATION,
        active_weights: updatedWeights,
        draft_weights: updatedWeights,
        version: 2,
        replay_pending: false,
      },
      replayed_proposals: 5,
    });

    const onApplied = vi.fn();
    render(<CalibrationPanel canEdit={true} onApplied={onApplied} />);

    expect(
      await screen.findByText(/Neo4j disabled \(NEO4J_ENABLED=false\)/i)
    ).toBeInTheDocument();
    const graphInput = screen.getByLabelText("Graph Lineage percentage");
    expect(graphInput).toBeDisabled();

    // Change Semantic DNA from 20 -> 30 (total becomes 110% -> invalid)
    const semanticInput = screen.getByLabelText("Semantic DNA percentage");
    fireEvent.change(semanticInput, { target: { value: "30" } });
    expect(
      screen.getByText(/Calibration weights must sum to exactly 100%/i)
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Save Draft/i })).toBeDisabled();

    // Adjust back to valid 100% (Semantic 25%, Proposed Solution 10%)
    fireEvent.change(semanticInput, { target: { value: "25" } });
    fireEvent.change(screen.getByLabelText("Proposed Solution percentage"), {
      target: { value: "10" },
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

  it("renders 10-factor breakdown with N/A for missing sections and unlocks Graph Lineage when Neo4j is enabled", async () => {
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
      await screen.findByText(/10-Factor similarity breakdown/i)
    ).toBeInTheDocument();
    expect(screen.getAllByText(/N\/A · section missing/i).length).toBe(2);
    expect(screen.getByText(/Offline · Neo4j disabled/i)).toBeInTheDocument();

    mockFetchCalibrationConfig.mockResolvedValue({
      ...SAMPLE_CALIBRATION,
      graph_lineage_locked: false,
      graph_lineage_note:
        "Live Neo4j :EVOLVED_FROM proximity (non-fatal fallback if offline)",
    });
    render(<CalibrationPanel canEdit={true} />);
    const unlockedGraphInput = await screen.findByLabelText(
      "Graph Lineage percentage"
    );
    expect(unlockedGraphInput).not.toBeDisabled();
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

  it("renders plain-English overlap summary, clustered 10-factor breakdown, structured tags, and semantic-retained threshold clarification", async () => {
    mockUseAuth.mockReturnValue({
      activeWorkspace: {
        id: "ws-1",
        slug: "default-university",
        name: "Computer Science · FYP Workspace",
        role: "faculty_evaluator",
        min_similarity_score_pct: 15,
      },
    });
    mockFetchProposalSimilarity.mockResolvedValue({
      ...SAMPLE_REPORT,
      proposal_title: "AI CYBER-TWIN",
      proposal_domain: "Cybersecurity / Healthcare",
      overall_novelty_score: 87.2,
      max_archive_overlap: 12.8,
      max_semantic_score: 0.24,
      matches: [
        {
          ...SAMPLE_REPORT.matches[0],
          target_title: "CyberShield AI",
          target_domain: "Cybersecurity / Network Security",
          target_code: "FYP-2026-8912",
          composite_score: 0.128,
          semantic_score: 0.24,
          factor_scores: {
            semantic: 0.24,
            problem_statement: 0.08,
            proposed_solution: 0.14,
            objectives: 0.11,
            research_questions: null,
            key_features: 0.19,
            architecture: 0.1,
            tech_stack: 0.08,
            datasets_inputs: null,
            graph_lineage: null,
          },
          snippets: {
            source_problem_excerpt:
              "Existing cybersecurity controls provide alerts without clinical context.",
            target_problem_excerpt:
              "Existing intrusion detection tools generate alerts requiring manual triage.",
            source_solution_excerpt:
              "Digital Twin with controlled agentic AI workflow and verification.",
            target_solution_excerpt:
              "Agentic AI decision-making with controlled response verification.",
            shared_phrases: ["controlled", "verification"],
            shared_concepts: ["cybersecurity", "agentic ai"],
            shared_tools: ["Machine Learning"],
            shared_datasets: ["Public cybersecurity datasets"],
          },
        },
      ],
    });

    render(
      <NoveltySimilarityView
        selectedProposal={null}
        proposals={[
          {
            id: "prop-1",
            tenant_id: "default-university",
            uploaded_by: "u-1",
            original_filename: "AI_CYBER-TWIN.pdf",
            content_type: "application/pdf",
            file_size_bytes: 1024,
            sha256_hash: "abc",
            status: "DNA_EXTRACTED",
            error_message: null,
            page_count: 11,
            title: "AI CYBER-TWIN",
            domain: "Cybersecurity / Healthcare",
            created_at: "2026-12-30T00:00:00Z",
            updated_at: "2026-12-30T00:00:00Z",
          },
        ]}
      />
    );

    // Threshold badge clarifies semantic-retained matches (<15% composite)
    expect(
      await screen.findByText(/Min Score: 15% · Semantic ≥ 15% retained/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Semantic-retained \(<15%\)/i)).toBeInTheDocument();

    // Plain-English overlap summary with What overlaps & What differs
    const summaryEl = screen.getByTestId("match-plain-summary");
    expect(summaryEl).toHaveTextContent(/12\.8% composite overlap/i);
    expect(summaryEl).toHaveTextContent(/What overlaps/i);
    expect(summaryEl).toHaveTextContent(/What differs/i);
    expect(summaryEl).toHaveTextContent(/Machine Learning/i);

    // 3 logical factor clusters
    expect(screen.getByText("Idea & Scope")).toBeInTheDocument();
    expect(screen.getByText("Design & Build")).toBeInTheDocument();
    expect(screen.getByText("Lineage")).toBeInTheDocument();

    // Structured overlap tags (concepts, tools, datasets, verbatim phrases)
    const tagsEl = screen.getByTestId("match-overlap-tags");
    expect(tagsEl).toHaveTextContent(/Concepts:/i);
    expect(tagsEl).toHaveTextContent(/cybersecurity/i);
    expect(tagsEl).toHaveTextContent(/Tools:/i);
    expect(tagsEl).toHaveTextContent(/Machine Learning/i);
    expect(tagsEl).toHaveTextContent(/Datasets:/i);
    expect(tagsEl).toHaveTextContent(/Public cybersecurity datasets/i);
    expect(tagsEl).toHaveTextContent(/Verbatim phrases:/i);

    // Clicking Inspect Overlap switches to target proposal and shows Back breadcrumb
    mockFetchProposalSimilarity.mockResolvedValueOnce({
      ...SAMPLE_REPORT,
      proposal_id: "prop-archive-1",
      proposal_title: "CyberShield AI",
      matches: [],
    });
    const inspectBtn = screen.getByRole("button", { name: /Inspect Overlap/i });
    fireEvent.click(inspectBtn);
    expect(
      await screen.findByTestId("overlap-back-breadcrumb")
    ).toHaveTextContent(/Back to AI CYBER-TWIN/i);
  });
});
