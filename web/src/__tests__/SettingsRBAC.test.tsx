import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { SettingsView } from "../components/views/SettingsView";

vi.mock("../api/workspaces", () => ({
  getWorkspaceRBAC: vi.fn(),
  updateWorkspaceSettings: vi.fn(),
}));

import { getWorkspaceRBAC, updateWorkspaceSettings } from "../api/workspaces";

const basePermissions = [
  {
    key: "view_proposals",
    label: "View proposals",
    student_submitter: "Own team",
    supervisor: "Assigned teams",
    faculty_evaluator: "Read-only archive",
    tenant_admin: "allowed",
  },
  {
    key: "allocate_teams_and_edit_ids",
    label: "Allocate teams & edit IDs",
    student_submitter: null,
    supervisor: null,
    faculty_evaluator: "is_convener only",
    tenant_admin: "allowed",
  },
  {
    key: "provision_staff",
    label: "Provision staff",
    student_submitter: null,
    supervisor: null,
    faculty_evaluator: null,
    tenant_admin: "allowed",
  },
];

const baseWorkspace = {
  id: "ws-1",
  slug: "cs-dept",
  name: "Computer Science · FYP Workspace",
  description: "FYP",
  is_convener: false,
  registration_id: null,
  proposal_count: 5,
  isolation_enforced: true,
  max_upload_size_mb: 50,
  min_similarity_score_pct: 15,
  min_team_size: 2,
  max_team_size: 4,
};

describe("SettingsView (Tenant & RBAC Settings)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("disables configuration editing for non-admin roles and shows scope rules", async () => {
    vi.mocked(getWorkspaceRBAC).mockResolvedValueOnce({
      workspace: { ...baseWorkspace, role: "student_submitter" },
      active_role: "student_submitter",
      is_convener: false,
      can_manage_settings: false,
      permissions: basePermissions,
      scope_rules: ["Student Submitter: own team only."],
      settings: {
        isolation_enforced: true,
        max_upload_size_mb: 50,
        min_similarity_score_pct: 15,
        min_team_size: 2,
        max_team_size: 4,
      },
    });

    render(<SettingsView />);

    expect(
      await screen.findByRole("heading", { level: 1, name: "Role permissions" })
    ).toBeInTheDocument();
    expect(screen.getByText("Isolation enforced")).toBeInTheDocument();
    expect(screen.getByText("is_convener only")).toBeInTheDocument();
    expect(
      screen.getByText("Tenant Admin role required to edit settings.")
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Save Configuration" })
    ).toBeDisabled();
  });

  it("allows Tenant Admin to update and persist workspace configuration", async () => {
    vi.mocked(getWorkspaceRBAC).mockResolvedValueOnce({
      workspace: { ...baseWorkspace, role: "tenant_admin" },
      active_role: "tenant_admin",
      is_convener: false,
      can_manage_settings: true,
      permissions: basePermissions,
      scope_rules: ["Tenant Admin: owns staff provisioning."],
      settings: {
        isolation_enforced: true,
        max_upload_size_mb: 50,
        min_similarity_score_pct: 15,
        min_team_size: 2,
        max_team_size: 4,
      },
    });

    vi.mocked(updateWorkspaceSettings).mockResolvedValueOnce({
      workspace: {
        ...baseWorkspace,
        role: "tenant_admin",
        max_upload_size_mb: 35,
        min_similarity_score_pct: 20,
      },
      active_role: "tenant_admin",
      is_convener: false,
      can_manage_settings: true,
      permissions: basePermissions,
      scope_rules: ["Tenant Admin: owns staff provisioning."],
      settings: {
        isolation_enforced: true,
        max_upload_size_mb: 35,
        min_similarity_score_pct: 20,
        min_team_size: 2,
        max_team_size: 4,
      },
    });

    const onSettingsSaved = vi.fn();
    render(<SettingsView onSettingsSaved={onSettingsSaved} />);

    const uploadInput = await screen.findByLabelText("Maximum upload size");
    const simInput = screen.getByLabelText("Minimum similarity score");
    fireEvent.change(uploadInput, { target: { value: "35" } });
    fireEvent.change(simInput, { target: { value: "20" } });
    fireEvent.click(screen.getByRole("button", { name: "Save Configuration" }));

    await waitFor(() => {
      expect(updateWorkspaceSettings).toHaveBeenCalledWith({
        max_upload_size_mb: 35,
        min_similarity_score_pct: 20,
        active_fyp_tenure: "Fall 2026",
      });
    });
    expect(onSettingsSaved).toHaveBeenCalledWith({
      max_upload_size_mb: 35,
      min_similarity_score_pct: 20,
    });
    expect(screen.getByText("Tenant configuration saved.")).toBeInTheDocument();
  });
});
