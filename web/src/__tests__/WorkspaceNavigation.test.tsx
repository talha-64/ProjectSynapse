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
      proposal_count: 0,
      isolation_enforced: true,
      max_upload_size_mb: 50,
      min_similarity_score_pct: 15,
    },
    active_role: "tenant_admin",
    can_manage_settings: true,
    permissions: [
      {
        key: "view_proposals",
        label: "View proposals",
        student_submitter: "Own team",
        supervisor: "Assigned teams",
        faculty_evaluator: "allowed",
        tenant_admin: "allowed",
      },
    ],
    settings: {
      isolation_enforced: true,
      max_upload_size_mb: 50,
      min_similarity_score_pct: 15,
    },
  }),
  updateWorkspaceSettings: vi.fn(),
}));

const initialSession = {
  user: {
    id: "user-1",
    email: "admin@univ.edu",
    full_name: "Dr. Hira Khan",
    registration_id: null,
    is_active: true,
    created_at: "2026-12-20T00:00:00Z",
  },
  workspaces: [
    {
      id: "ws-1",
      slug: "default-university",
      name: "Computer Science · FYP Workspace",
      description: "FYP workspace",
      role: "tenant_admin" as const,
      proposal_count: 0,
      isolation_enforced: true,
      max_upload_size_mb: 50,
      min_similarity_score_pct: 15,
    },
  ],
  activeWorkspace: {
    id: "ws-1",
    slug: "default-university",
    name: "Computer Science · FYP Workspace",
    description: "FYP workspace",
    role: "tenant_admin" as const,
    proposal_count: 0,
    isolation_enforced: true,
    max_upload_size_mb: 50,
    min_similarity_score_pct: 15,
  },
  activeRole: "tenant_admin" as const,
};

describe("WorkspaceNavigation (7 routes, hash persistence & drawer close)", () => {
  beforeEach(() => {
    window.location.hash = "#/proposals";
  });

  it("parses valid and invalid hashes predictably", () => {
    expect(parseHashRoute("#/novelty").route).toBe("novelty");
    expect(parseHashRoute("#/knowledge-graph").route).toBe("knowledge-graph");
    expect(parseHashRoute("#/clearance").route).toBe("clearance");
    expect(parseHashRoute("#/live-review").route).toBe("live-review");
    expect(parseHashRoute("#/audit").route).toBe("audit");
    expect(parseHashRoute("#/settings").route).toBe("settings");
    expect(parseHashRoute("#/sign-in").route).toBe("sign-in");
    expect(parseHashRoute("#/reset-password?token=abc").query.get("token")).toBe("abc");
    expect(parseHashRoute("#/unknown-route").route).toBe("proposals");
    expect(parseHashRoute("").route).toBe("proposals");
    expect(routeToHash("settings")).toBe("#/settings");
  });

  it("switches across all 7 sidebar routes, updates aria-current and hash", async () => {
    render(
      <AuthProvider initialSession={initialSession}>
        <App />
      </AuthProvider>
    );

    const proposalsBtn = screen.getByRole("button", { name: "Proposals" });
    expect(proposalsBtn).toHaveAttribute("aria-current", "page");
    expect(
      screen.getByRole("button", { name: "Export DNA JSON" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Upload Proposal" })
    ).toBeInTheDocument();

    const secondaryChecks: Array<{
      buttonName: string;
      expectedHash: string;
      headingText: string;
    }> = [
      {
        buttonName: "Novelty & Similarity",
        expectedHash: "#/novelty",
        headingText: "Novelty & Similarity",
      },
      {
        buttonName: "Knowledge Graph & Idea Space",
        expectedHash: "#/knowledge-graph",
        headingText: "Knowledge Graph & Idea Space",
      },
      {
        buttonName: "Pitch & IP Clearance",
        expectedHash: "#/clearance",
        headingText: "Pitch & IP Clearance",
      },
      {
        buttonName: "Live Review & Calibration",
        expectedHash: "#/live-review",
        headingText: "Live Review & Calibration",
      },
      {
        buttonName: "Audit & Benchmarks",
        expectedHash: "#/audit",
        headingText: "Audit & Benchmarks",
      },
    ];

    for (const check of secondaryChecks) {
      const navButton = screen.getByRole("button", { name: check.buttonName });
      fireEvent.click(navButton);

      expect(navButton).toHaveAttribute("aria-current", "page");
      expect(window.location.hash).toBe(check.expectedHash);
      expect(
        screen.getByRole("heading", { level: 1, name: check.headingText })
      ).toBeInTheDocument();
    }

    // Settings route loads 2-column Tenant & RBAC Settings
    const settingsBtn = screen.getByRole("button", { name: "Settings" });
    fireEvent.click(settingsBtn);
    expect(settingsBtn).toHaveAttribute("aria-current", "page");
    expect(window.location.hash).toBe("#/settings");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Role permissions" })
    ).toBeInTheDocument();
  });

  it("closes the mobile hamburger drawer on route selection and responds to hashchange (Back/Forward)", async () => {
    render(
      <AuthProvider initialSession={initialSession}>
        <App />
      </AuthProvider>
    );

    const menuButton = screen.getByRole("button", {
      name: "Open workspace navigation",
    });
    fireEvent.click(menuButton);
    expect(menuButton).toHaveAttribute("aria-expanded", "true");

    fireEvent.click(
      screen.getByRole("button", { name: "Novelty & Similarity" })
    );
    expect(menuButton).toHaveAttribute("aria-expanded", "false");
    expect(
      screen.getByRole("heading", { level: 1, name: "Novelty & Similarity" })
    ).toBeInTheDocument();

    window.location.hash = "#/audit";
    fireEvent(window, new HashChangeEvent("hashchange"));

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { level: 1, name: "Audit & Benchmarks" })
      ).toBeInTheDocument();
    });
  });
});
