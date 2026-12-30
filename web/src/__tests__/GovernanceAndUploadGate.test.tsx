import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProposalUploadZone } from "../components/ProposalUploadZone";
import { GovernanceView } from "../components/views/GovernanceView";
import { HomeView } from "../components/views/HomeView";
import { StaffProvisioningView } from "../components/views/StaffProvisioningView";

vi.mock("../api/governance", () => ({
  getGovernanceOverview: vi.fn(),
  assignTeamSupervisor: vi.fn(),
  updateStudentRegistrationId: vi.fn(),
  listWorkspaceStaff: vi.fn(),
  provisionStaffAccount: vi.fn(),
  updateStaffConvener: vi.fn(),
}));

vi.mock("../api/teams", () => ({
  createStudentTeam: vi.fn(),
  joinTeamByCode: vi.fn(),
  rotateTeamJoinCode: vi.fn(),
  toggleTeamJoinCode: vi.fn(),
  getSupervisorAssignedRoster: vi.fn(),
}));

import {
  getGovernanceOverview,
  listWorkspaceStaff,
  provisionStaffAccount,
} from "../api/governance";
import {
  getSupervisorAssignedRoster,
  joinTeamByCode,
  rotateTeamJoinCode,
} from "../api/teams";

describe("Governance, Team Join Codes, Roster Visibility & Upload Gate UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders Upload locked state and 3-step readiness checklist when supervisor is missing", () => {
    render(
      <ProposalUploadZone
        isUploading={false}
        onUpload={vi.fn()}
        maxSizeMb={50}
        uploadGate={{
          isLocked: true,
          teamCreated: true,
          supervisorAssigned: false,
          cohortLabel: "Fall 2026",
          statusLabel: "Awaiting supervisor",
        }}
      />
    );

    expect(screen.getByText("Upload locked")).toBeInTheDocument();
    expect(screen.getByText("Before you can upload")).toBeInTheDocument();
    expect(screen.getByText("Team created")).toBeInTheDocument();
    expect(
      screen.getByText("Supervisor assigned by Convener/Admin")
    ).toBeInTheDocument();
    expect(screen.getByText("File ≤ 50 MB")).toBeInTheDocument();
    expect(screen.queryByTestId("proposal-file-input")).not.toBeInTheDocument();
  });

  it("unlocks upload zone and displays Test mode notice when supervisor gate is bypassed", () => {
    render(
      <ProposalUploadZone
        isUploading={false}
        onUpload={vi.fn()}
        maxSizeMb={50}
        uploadGate={{
          isLocked: false,
          teamCreated: true,
          supervisorAssigned: false,
          supervisorGateBypassed: true,
          cohortLabel: "Fall 2026",
          statusLabel: "forming",
        }}
      />
    );

    expect(
      screen.getByTestId("supervisor-gate-bypass-notice")
    ).toHaveTextContent(/Test mode: supervisor gate bypassed/i);
    expect(screen.getByTestId("proposal-file-input")).toBeInTheDocument();
    expect(screen.queryByText("Upload locked")).not.toBeInTheDocument();
  });

  it("renders Join Team by Code for teamless students and Team Join Code controls for leads (no email invites)", async () => {
    vi.mocked(joinTeamByCode).mockResolvedValueOnce({
      id: "t-1",
      workspace_id: "ws-1",
      team_name: "ClinicAtlas",
      cohort: "Fall 2026",
      lead_user_id: "u-lead",
      supervisor_user_id: null,
      supervisor_name: null,
      status: "awaiting_supervisor",
      join_code: "CLIN-2026",
      join_code_enabled: true,
      join_code_rotated_at: "2026-12-29T00:00:00Z",
      is_lead: false,
      accepted_member_count: 2,
      min_team_size: 2,
      max_team_size: 4,
      can_invite_more: true,
      upload_unlocked: false,
      members: [],
      created_at: "2026-12-29T00:00:00Z",
    });

    const onRefresh = vi.fn().mockResolvedValue(undefined);
    const { rerender } = render(
      <HomeView
        workspaceName="Computer Science · FYP Workspace"
        activeRole="student_submitter"
        isConvener={false}
        proposals={[]}
        teamOverview={{
          team: null,
          min_team_size: 2,
          max_team_size: 4,
          max_upload_size_mb: 50,
        }}
        onRefreshTeam={onRefresh}
        onNavigateRoute={vi.fn()}
      />
    );

    expect(screen.getByText("Join Team by Code")).toBeInTheDocument();
    expect(
      screen.queryByText(/Invite by University Email/i)
    ).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Team join code"), {
      target: { value: "CLIN-2026" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Join Team" }));

    await waitFor(() => {
      expect(joinTeamByCode).toHaveBeenCalledWith("CLIN-2026");
      expect(onRefresh).toHaveBeenCalled();
    });

    // Now render as team lead -> shows Team Join Code + Regenerate
    vi.mocked(rotateTeamJoinCode).mockResolvedValueOnce({
      id: "t-1",
      workspace_id: "ws-1",
      team_name: "Project Synapse",
      cohort: "Fall 2026",
      lead_user_id: "u-lead",
      supervisor_user_id: null,
      supervisor_name: null,
      status: "forming",
      join_code: "ABCD-EFGH",
      join_code_enabled: true,
      join_code_rotated_at: "2026-12-29T00:00:00Z",
      is_lead: true,
      accepted_member_count: 1,
      min_team_size: 2,
      max_team_size: 4,
      can_invite_more: true,
      upload_unlocked: false,
      members: [],
      created_at: "2026-12-29T00:00:00Z",
    });

    rerender(
      <HomeView
        workspaceName="Computer Science · FYP Workspace"
        activeRole="student_submitter"
        isConvener={false}
        proposals={[]}
        teamOverview={{
          team: {
            id: "t-1",
            workspace_id: "ws-1",
            team_name: "Project Synapse",
            cohort: "Fall 2026",
            lead_user_id: "u-lead",
            supervisor_user_id: null,
            supervisor_name: null,
            status: "forming",
            join_code: "SYNA-2026",
            join_code_enabled: true,
            join_code_rotated_at: "2026-12-29T00:00:00Z",
            is_lead: true,
            accepted_member_count: 1,
            min_team_size: 2,
            max_team_size: 4,
            can_invite_more: true,
            upload_unlocked: false,
            members: [],
            created_at: "2026-12-29T00:00:00Z",
          },
          min_team_size: 2,
          max_team_size: 4,
          max_upload_size_mb: 50,
        }}
        onRefreshTeam={onRefresh}
        onNavigateRoute={vi.fn()}
      />
    );

    expect(screen.getByTestId("team-join-code")).toHaveTextContent("SYNA-2026");
    fireEvent.click(screen.getByRole("button", { name: /Regenerate/i }));
    await waitFor(() => {
      expect(rotateTeamJoinCode).toHaveBeenCalledWith("t-1");
    });
  });

  it("renders separate Teams and Students tabs (with Unassigned filter) in GovernanceView for non-convener Evaluator", async () => {
    vi.mocked(getGovernanceOverview).mockResolvedValueOnce({
      can_edit: false,
      active_role: "faculty_evaluator",
      is_convener: false,
      teams: [
        {
          id: "t-1",
          team_name: "ClinicAtlas",
          cohort: "Fall 2026",
          lead_name: "Sara Malik",
          status: "awaiting_supervisor",
          member_count: 2,
          max_team_size: 4,
          join_code: "CLIN-2026",
          join_code_enabled: true,
          supervisor_user_id: null,
          supervisor_name: null,
        },
      ],
      supervisors: [],
      students: [
        {
          user_id: "s-1",
          full_name: "Sara Malik",
          email: "sara@example.edu",
          registration_id: "FYPCS-F26-RG301",
          team_id: "t-1",
          team_name: "ClinicAtlas",
          team_status: "awaiting_supervisor",
          role_in_team: "lead",
          supervisor_user_id: null,
          supervisor_name: null,
        },
        {
          user_id: "s-2",
          full_name: "Ayesha Noor",
          email: "ayesha.noor@example.edu",
          registration_id: null,
          team_id: null,
          team_name: null,
          team_status: null,
          role_in_team: null,
          supervisor_user_id: null,
          supervisor_name: null,
        },
      ],
    });

    render(<GovernanceView />);

    expect(
      await screen.findByText(/Read-only view: your Faculty Evaluator account/i)
    ).toBeInTheDocument();
    expect(screen.getByText("ClinicAtlas")).toBeInTheDocument();
    expect(screen.queryByRole("combobox")).not.toBeInTheDocument();

    // Switch to Students tab and filter Unassigned
    fireEvent.click(screen.getByRole("tab", { name: /Students \(2\)/i }));
    expect(screen.getByText("Ayesha Noor")).toBeInTheDocument();
    expect(screen.getByText("Sara Malik")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Unassigned \(1\)/i }));
    expect(screen.getByText("Ayesha Noor")).toBeInTheDocument();
    expect(screen.queryByText("Sara Malik")).not.toBeInTheDocument();
  });

  it("renders My Assigned Teams & Students tabs for Supervisor HomeView", async () => {
    vi.mocked(getSupervisorAssignedRoster).mockResolvedValueOnce({
      teams: [
        {
          id: "t-1",
          workspace_id: "ws-1",
          team_name: "Project Synapse",
          cohort: "Fall 2026",
          lead_user_id: "u-1",
          supervisor_user_id: "sup-1",
          supervisor_name: "Ma'am Asima Afzal",
          status: "active",
          join_code: "SYNA-2026",
          join_code_enabled: true,
          join_code_rotated_at: "2026-12-29T00:00:00Z",
          is_lead: false,
          accepted_member_count: 3,
          min_team_size: 2,
          max_team_size: 4,
          can_invite_more: true,
          upload_unlocked: true,
          members: [],
          created_at: "2026-12-29T00:00:00Z",
        },
      ],
      students: [
        {
          user_id: "u-1",
          full_name: "Muhammad Talha",
          email: "talha@example.edu",
          registration_id: "FYPCS-F26-RG278",
          team_id: "t-1",
          team_name: "Project Synapse",
          team_status: "active",
          role_in_team: "lead",
        },
      ],
    });

    render(
      <HomeView
        workspaceName="Computer Science · FYP Workspace"
        activeRole="supervisor"
        isConvener={false}
        proposals={[]}
        teamOverview={null}
        onRefreshTeam={vi.fn()}
        onNavigateRoute={vi.fn()}
      />
    );

    expect(
      await screen.findByText("My Assigned Teams & Students")
    ).toBeInTheDocument();
    expect(screen.getByText("Project Synapse")).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole("button", { name: /Assigned Students \(1\)/i })
    );
    expect(screen.getByText("Muhammad Talha")).toBeInTheDocument();
    expect(screen.getByText("FYPCS-F26-RG278")).toBeInTheDocument();
  });

  it("opens Provision Staff drawer, prevents is_convener on Supervisor, and displays one-time temporary password", async () => {
    vi.mocked(listWorkspaceStaff).mockResolvedValueOnce({ items: [], total: 0 });
    vi.mocked(provisionStaffAccount).mockResolvedValueOnce({
      staff: {
        user_id: "u-new",
        full_name: "Dr. Amina Raza",
        email: "amina.raza@example.edu",
        role: "faculty_evaluator",
        is_convener: true,
        invite_status: "invited",
        credentials_status: "temporary_issued",
        must_change_password: true,
        created_at: "2026-12-28T00:00:00Z",
      },
      temporary_password: "Syn-TempPass123456",
    });

    render(<StaffProvisioningView />);

    fireEvent.click(
      await screen.findByRole("button", { name: "Provision Staff" })
    );

    const convenerCheckbox = screen.getByRole("checkbox");
    expect(convenerCheckbox).toBeDisabled();

    fireEvent.change(screen.getByLabelText("Full name"), {
      target: { value: "Dr. Amina Raza" },
    });
    fireEvent.change(screen.getByLabelText("University email"), {
      target: { value: "amina.raza@example.edu" },
    });
    fireEvent.change(screen.getByLabelText("Role"), {
      target: { value: "faculty_evaluator" },
    });
    expect(convenerCheckbox).not.toBeDisabled();
    fireEvent.click(convenerCheckbox);

    fireEvent.click(
      screen.getByRole("button", { name: "Provision & Send Invite" })
    );

    await waitFor(() => {
      expect(provisionStaffAccount).toHaveBeenCalledWith({
        full_name: "Dr. Amina Raza",
        email: "amina.raza@example.edu",
        role: "faculty_evaluator",
        is_convener: true,
      });
    });
    expect(screen.getByText("Syn-TempPass123456")).toBeInTheDocument();
  });
});
