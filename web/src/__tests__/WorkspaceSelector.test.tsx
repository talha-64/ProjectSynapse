import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../context/AuthContext";

vi.mock("../api/proposals", () => ({
  listProposals: vi.fn().mockResolvedValue({ items: [], total: 0, limit: 30, offset: 0 }),
  getProposal: vi.fn(),
  ingestProposal: vi.fn(),
}));

vi.mock("../api/workspaces", () => ({
  listWorkspaces: vi.fn(),
  switchWorkspace: vi.fn().mockResolvedValue({
    access_token: "ws-scoped-token",
    token_type: "bearer",
    expires_in: 900,
    active_workspace: {
      id: "ws-2",
      slug: "se-dept",
      name: "Software Engineering · FYP",
      description: "SE proposals",
      role: "faculty_evaluator",
      is_convener: false,
      registration_id: null,
      proposal_count: 12,
      isolation_enforced: true,
      max_upload_size_mb: 50,
      min_similarity_score_pct: 15,
      min_team_size: 2,
      max_team_size: 4,
    },
    active_role: "faculty_evaluator",
    is_convener: false,
  }),
  getWorkspaceRBAC: vi.fn(),
  updateWorkspaceSettings: vi.fn(),
}));

describe("WorkspaceSelector & role-gated upload visibility", () => {
  it("lets authenticated user pick a workspace and hides Upload Proposal for Faculty Evaluator", async () => {
    window.location.hash = "#/workspaces";

    render(
      <AuthProvider
        initialSession={{
          user: {
            id: "u-2",
            email: "eval@univ.edu",
            full_name: "Touseef Javaid",
            registration_id: null,
            is_active: true,
            must_change_password: false,
            created_at: "2026-12-28T00:00:00Z",
          },
          workspaces: [
            {
              id: "ws-1",
              slug: "cs-dept",
              name: "Computer Science · FYP Workspace",
              description: "CS proposals",
              role: "supervisor",
              is_convener: false,
              registration_id: null,
              proposal_count: 38,
              isolation_enforced: true,
              max_upload_size_mb: 50,
              min_similarity_score_pct: 15,
              min_team_size: 2,
              max_team_size: 4,
            },
            {
              id: "ws-2",
              slug: "se-dept",
              name: "Software Engineering · FYP",
              description: "SE proposals",
              role: "faculty_evaluator",
              is_convener: false,
              registration_id: null,
              proposal_count: 12,
              isolation_enforced: true,
              max_upload_size_mb: 50,
              min_similarity_score_pct: 15,
              min_team_size: 2,
              max_team_size: 4,
            },
          ],
          activeWorkspace: null,
          activeRole: null,
        }}
      >
        <App />
      </AuthProvider>
    );

    expect(
      screen.getByRole("heading", { level: 1, name: "Choose a workspace" })
    ).toBeInTheDocument();
    expect(screen.getByText("2 workspaces")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("radio", { name: /Software Engineering/i })
    );
    fireEvent.click(screen.getByRole("button", { name: /Enter Workspace/i }));

    await waitFor(() => {
      expect(window.location.hash).toBe("#/home");
    });

    fireEvent.click(screen.getAllByRole("button", { name: "Proposals" })[0]);
    expect(
      screen.queryByRole("button", { name: "Upload Proposal" })
    ).not.toBeInTheDocument();
    expect(
      screen.getByText(/Proposal submission is restricted to Student Submitter/i)
    ).toBeInTheDocument();
  });
});
