import type {
  GovernanceOverview,
  GovernanceStudentItem,
  GovernanceTeamItem,
  ProvisionStaffResponse,
  ProvisionableStaffRole,
  StaffAccount,
} from "../types/auth";
import { ApiError, apiFetch, parseErrorMessage } from "./client";

export async function listWorkspaceStaff(): Promise<{
  items: StaffAccount[];
  total: number;
}> {
  const response = await apiFetch("/api/v1/workspaces/current/staff");
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as { items: StaffAccount[]; total: number };
}

export async function provisionStaffAccount(payload: {
  full_name: string;
  email: string;
  role: ProvisionableStaffRole;
  is_convener: boolean;
}): Promise<ProvisionStaffResponse> {
  const response = await apiFetch("/api/v1/workspaces/current/staff", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as ProvisionStaffResponse;
}

export async function updateStaffConvener(
  userId: string,
  isConvener: boolean
): Promise<StaffAccount> {
  const response = await apiFetch(
    `/api/v1/workspaces/current/staff/${encodeURIComponent(userId)}/convener`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ is_convener: isConvener }),
    }
  );
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as StaffAccount;
}

export async function getGovernanceOverview(): Promise<GovernanceOverview> {
  const response = await apiFetch("/api/v1/governance/overview");
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as GovernanceOverview;
}

export async function assignTeamSupervisor(
  teamId: string,
  supervisorUserId: string | null
): Promise<GovernanceTeamItem> {
  const response = await apiFetch(
    `/api/v1/governance/teams/${encodeURIComponent(teamId)}/supervisor`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ supervisor_user_id: supervisorUserId }),
    }
  );
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as GovernanceTeamItem;
}

export async function updateStudentRegistrationId(
  userId: string,
  registrationId: string | null
): Promise<GovernanceStudentItem> {
  const response = await apiFetch(
    `/api/v1/governance/students/${encodeURIComponent(userId)}/registration-id`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ registration_id: registrationId }),
    }
  );
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as GovernanceStudentItem;
}
