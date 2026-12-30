import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { KnowledgeGraphView } from "../components/views/KnowledgeGraphView";

const mockUseAuth = vi.fn();

vi.mock("../context/AuthContext", () => ({
  useAuth: () => mockUseAuth(),
}));

const mockFetchLineageGraph = vi.fn();
const mockSyncWorkspaceGraph = vi.fn();

vi.mock("../api/graph", () => ({
  fetchLineageGraph: (...args: unknown[]) => mockFetchLineageGraph(...args),
  syncWorkspaceGraph: (...args: unknown[]) => mockSyncWorkspaceGraph(...args),
}));

const SAMPLE_GRAPH = {
  workspace_id: "ws-1",
  graph_source: "neo4j" as const,
  neo4j_enabled: true,
  neo4j_status: "connected" as const,
  status_message: null,
  counts: {
    proposal_nodes: 2,
    team_nodes: 1,
    tech_stack_nodes: 3,
    domain_nodes: 1,
    evolved_from_edges: 1,
  },
  nodes: [
    {
      id: "prop-1",
      title: "Project Synapse",
      domain: "EdTech & Academic Intelligence",
      team_id: "team-1",
      team_name: "Team Synapse",
      uploaded_by_name: "Muhammad Talha",
      supervisor_name: "Ma'am Asima Afzal",
      tech_stack: ["FastAPI", "PostgreSQL", "Neo4j"],
      is_ancestor_only: false,
      created_at: "2026-12-29T00:00:00Z",
    },
    {
      id: "prop-archive",
      title: "Smart Thesis Repository",
      domain: "EdTech & Academic Intelligence",
      team_id: null,
      team_name: null,
      uploaded_by_name: null,
      supervisor_name: null,
      tech_stack: ["FastAPI", "PostgreSQL"],
      is_ancestor_only: true,
      created_at: "2024-06-01T00:00:00Z",
    },
  ],
  edges: [
    {
      id: "edge-1",
      source_proposal_id: "prop-1",
      source_title: "Project Synapse",
      target_proposal_id: "prop-archive",
      target_title: "Smart Thesis Repository",
      relationship: ":EVOLVED_FROM" as const,
      composite_score: 0.784,
      shared_stack: ["FastAPI", "PostgreSQL"],
      verdict_note: "Valid evolution adding Neo4j lineage.",
      decided_by_name: "Touseef Javaid",
      decided_at: "2026-12-29T01:00:00Z",
    },
  ],
  domains: [
    {
      domain: "EdTech & Academic Intelligence",
      proposal_count: 2,
    },
  ],
};

describe("KnowledgeGraphView", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    mockUseAuth.mockReturnValue({
      activeWorkspace: { id: "ws-1", name: "CS FYP Workspace" },
      activeRole: "student_submitter",
    });
  });

  it("renders live nodes, :EVOLVED_FROM edges, shared stack chips, and domain counts", async () => {
    mockFetchLineageGraph.mockResolvedValue(SAMPLE_GRAPH);

    render(<KnowledgeGraphView />);

    expect(
      await screen.findByText(/Neo4j Live · Connected:/i)
    ).toBeInTheDocument();
    expect(screen.getAllByText("Project Synapse").length).toBeGreaterThan(0);
    expect(
      screen.getAllByText("Smart Thesis Repository").length
    ).toBeGreaterThan(0);
    expect(screen.getByText(/Composite 78\.4%/i)).toBeInTheDocument();
    expect(
      screen.getByText(/Valid evolution adding Neo4j lineage\./i)
    ).toBeInTheDocument();
    expect(screen.getByText(/Verified by Touseef Javaid/i)).toBeInTheDocument();
    expect(screen.getByText("2 proposals")).toBeInTheDocument();
    // Non-admin does not see Sync to Neo4j button
    expect(
      screen.queryByRole("button", { name: /Sync to Neo4j/i })
    ).not.toBeInTheDocument();
  });

  it("renders graceful PostgreSQL fallback banner when Neo4j is unavailable", async () => {
    mockFetchLineageGraph.mockResolvedValue({
      ...SAMPLE_GRAPH,
      graph_source: "postgres_fallback",
      neo4j_status: "unavailable",
      status_message:
        "Neo4j is temporarily unreachable; showing live PostgreSQL lineage fallback.",
    });

    render(<KnowledgeGraphView />);

    expect(
      await screen.findByText(
        /PostgreSQL Lineage Fallback · Neo4j Unavailable:/i
      )
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Neo4j is temporarily unreachable/i)
    ).toBeInTheDocument();
  });

  it("renders clean empty state when no verified :EVOLVED_FROM edges exist", async () => {
    mockFetchLineageGraph.mockResolvedValue({
      ...SAMPLE_GRAPH,
      counts: {
        ...SAMPLE_GRAPH.counts,
        evolved_from_edges: 0,
      },
      edges: [],
    });

    render(<KnowledgeGraphView />);

    expect(
      await screen.findByText(/lineage edges in your scope yet/i)
    ).toBeInTheDocument();
  });

  it("shows Sync to Neo4j button only for tenant_admin and triggers sync", async () => {
    mockUseAuth.mockReturnValue({
      activeWorkspace: { id: "ws-1", name: "CS FYP Workspace" },
      activeRole: "tenant_admin",
    });
    mockFetchLineageGraph.mockResolvedValue(SAMPLE_GRAPH);
    mockSyncWorkspaceGraph.mockResolvedValue({
      neo4j_status: "connected",
      synced_proposals: 2,
      synced_edges: 1,
      message: "Synced 2 proposal(s) and 1 :EVOLVED_FROM edge(s) to Neo4j.",
    });

    render(<KnowledgeGraphView />);

    const syncBtn = await screen.findByRole("button", {
      name: /Sync to Neo4j/i,
    });
    fireEvent.click(syncBtn);

    await waitFor(() => {
      expect(mockSyncWorkspaceGraph).toHaveBeenCalledTimes(1);
    });
    expect(
      await screen.findByText(/Synced 2 proposal\(s\) and 1 :EVOLVED_FROM/i)
    ).toBeInTheDocument();
  });
});
