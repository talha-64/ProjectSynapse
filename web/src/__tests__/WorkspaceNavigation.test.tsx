import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { AuthProvider } from "../context/AuthContext";
import { parseHashRoute, routeToHash } from "../types/navigation";

vi.mock("../api/proposals", () => ({
  listProposals: vi.fn().mockResolvedValue({
    items: [],
    total: 0,
    limit: 30,
    offset: 0,
  }),
  getProposal: vi.fn(),
  ingestProposal: vi.fn(),
}));

vi.mock("../api/teams", () => ({
  getMyTeamOverview: vi.fn().mockResolvedValue({
    team: null,
    min_team_size: 2,
    max_team_size: 4,
    max_upload_size_mb: 50,
  }),
  getSupervisorAssignedRoster: vi.fn().mockResolvedValue({
    teams: [],
    students: [],
  }),
}));

vi.mock("../api/workspaces", () => ({
  listWorkspaces: vi.fn().mockResolvedValue({ items: [], total: 0 }),
  switchWorkspace: vi.fn(),
  getWorkspaceRBAC: vi.fn().mockResolvedValue({
    workspace: {
      id: "ws-1",
      slug: "default-university",
      name: "Computer Science · FYP Workspace",
      description: "FYP workspace",
      role: "tenant_admin",
      is_convener: false,
      registration_id: null,
      proposal_count: 0,
      isolation_enforced: true,
      max_upload_size_mb: 50,
      min_similarity_score_pct: 15,
      min_team_size: 2,
      max_team_size: 4,
    },
    active_role: "tenant_admin",
    is_convener: false,
    can_manage_settings: true,
    permissions: [
      {
        key: "view_proposals",
        label: "View proposals",
        student_submitter: "Own team",
        supervisor: "Assigned teams",
        faculty_evaluator: "Read-only archive",
        tenant_admin: "allowed",
      },
    ],
    scope_rules: ["Student Submitter: own team only."],
    settings: {
      isolation_enforced: true,
      max_upload_size_mb: 50,
      min_similarity_score_pct: 15,
      min_team_size: 2,
      max_team_size: 4,
    },
  }),
  updateWorkspaceSettings: vi.fn(),
}));

const adminWorkspace = {
  id: "ws-1",
  slug: "default-university",
  name: "Computer Science · FYP Workspace",
  description: "FYP workspace",
  role: "tenant_admin" as const,
  is_convener: false,
  registration_id: null,
  proposal_count: 0,
  isolation_enforced: true,
  max_upload_size_mb: 50,
  min_similarity_score_pct: 15,
  min_team_size: 2,
  max_team_size: 4,
};

const adminSession = {
  user: {
    id: "user-1",
    email: "zobia.zafar@example.edu",
    full_name: "Ma'am Zobia Zafar",
    registration_id: null,
    is_active: true,
    must_change_password: false,
    created_at: "2026-12-28T00:00:00Z",
  },
  workspaces: [adminWorkspace],
  activeWorkspace: adminWorkspace,
  activeRole: "tenant_admin" as const,
};

describe("WorkspaceNavigation (role-filtered sidebar, 403 guard & hash persistence)", () => {
  beforeEach(() => {
    window.location.hash = "#/proposals";
  });

  it("parses valid and invalid hashes predictably", () => {
    expect(parseHashRoute("#/home").route).toBe("home");
    expect(parseHashRoute("#/novelty").route).toBe("novelty");
    expect(parseHashRoute("#/governance").route).toBe("governance");
    expect(parseHashRoute("#/staff-provisioning").route).toBe("staff-provisioning");
    expect(parseHashRoute("#/settings").route).toBe("settings");
    expect(parseHashRoute("#/sign-in").route).toBe("sign-in");
    expect(parseHashRoute("#/reset-password?token=abc").query.get("token")).toBe("abc");
    expect(parseHashRoute("#/unknown-route").route).toBe("home");
    expect(routeToHash("settings")).toBe("#/settings");
  });

  it("switches across allowed Tenant Admin sidebar routes and updates hash", async () => {
    render(
      <AuthProvider initialSession={adminSession}>
        <App />
      </AuthProvider>
    );

    const proposalsBtn = screen.getByRole("button", { name: "Proposals" });
    expect(proposalsBtn).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("button", { name: "Staff Provisioning" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Novelty & Similarity" }));
    expect(window.location.hash).toBe("#/novelty");
    expect(
      screen.getByRole("heading", { level: 1, name: "Novelty & Similarity" })
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Settings" }));
    expect(window.location.hash).toBe("#/settings");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Role permissions" })
    ).toBeInTheDocument();
  });

  it("filters sidebar for Student Submitter and renders 403 Restricted on unauthorized deep link", async () => {
    window.location.hash = "#/live-review";
    const studentWs = { ...adminWorkspace, role: "student_submitter" as const };

    render(
      <AuthProvider
        initialSession={{
          user: { ...adminSession.user, full_name: "Muhammad Talha" },
          workspaces: [studentWs],
          activeWorkspace: studentWs,
          activeRole: "student_submitter",
        }}
      >
        <App />
      </AuthProvider>
    );

    expect(
      screen.queryByRole("button", { name: "Staff Provisioning" })
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Audit & Benchmarks" })
    ).not.toBeInTheDocument();

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "403 · Access Restricted",
      })
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Route: #\/live-review · Active Role: student_submitter/i)
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Back to Home" }));
    await waitFor(() => {
      expect(window.location.hash).toBe("#/home");
    });
  });
});
