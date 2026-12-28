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
    faculty_evaluator: "allowed",
    tenant_admin: "allowed",
  },
  {
    key: "manage_roles_and_settings",
    label: "Manage roles and settings",
    student_submitter: null,
    supervisor: null,
    faculty_evaluator: null,
    tenant_admin: "allowed",
  },
];

describe("SettingsView (Tenant & RBAC Settings)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("disables configuration editing for non-admin roles", async () => {
    vi.mocked(getWorkspaceRBAC).mockResolvedValueOnce({
      workspace: {
        id: "ws-1",
        slug: "cs-dept",
        name: "Computer Science · FYP Workspace",
        description: "FYP",
        role: "student_submitter",
        proposal_count: 5,
        isolation_enforced: true,
        max_upload_size_mb: 50,
        min_similarity_score_pct: 15,
      },
      active_role: "student_submitter",
      can_manage_settings: false,
      permissions: basePermissions,
      settings: {
        isolation_enforced: true,
        max_upload_size_mb: 50,
        min_similarity_score_pct: 15,
      },
    });

    render(<SettingsView />);

    expect(
      await screen.findByRole("heading", { level: 1, name: "Role permissions" })
    ).toBeInTheDocument();
    expect(screen.getByText("Isolation enforced")).toBeInTheDocument();
    expect(
      screen.getByText("Tenant Admin role required to edit settings.")
    ).toBeInTheDocument();
    expect(
      screen.getByRole("button", { name: "Save Configuration" })
    ).toBeDisabled();
    expect(screen.getByLabelText("Maximum upload size")).toBeDisabled();
  });

  it("allows Tenant Admin to update and persist workspace configuration", async () => {
    vi.mocked(getWorkspaceRBAC).mockResolvedValueOnce({
      workspace: {
        id: "ws-1",
        slug: "cs-dept",
        name: "Computer Science · FYP Workspace",
        description: "FYP",
        role: "tenant_admin",
        proposal_count: 5,
        isolation_enforced: true,
        max_upload_size_mb: 50,
        min_similarity_score_pct: 15,
      },
      active_role: "tenant_admin",
      can_manage_settings: true,
      permissions: basePermissions,
      settings: {
        isolation_enforced: true,
        max_upload_size_mb: 50,
        min_similarity_score_pct: 15,
      },
    });

    vi.mocked(updateWorkspaceSettings).mockResolvedValueOnce({
      workspace: {
        id: "ws-1",
        slug: "cs-dept",
        name: "Computer Science · FYP Workspace",
        description: "FYP",
        role: "tenant_admin",
        proposal_count: 5,
        isolation_enforced: true,
        max_upload_size_mb: 35,
        min_similarity_score_pct: 20,
      },
      active_role: "tenant_admin",
      can_manage_settings: true,
      permissions: basePermissions,
      settings: {
        isolation_enforced: true,
        max_upload_size_mb: 35,
        min_similarity_score_pct: 20,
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
      });
    });
    expect(onSettingsSaved).toHaveBeenCalledWith({
      max_upload_size_mb: 35,
      min_similarity_score_pct: 20,
    });
    expect(screen.getByText("Tenant configuration saved.")).toBeInTheDocument();
  });
});
