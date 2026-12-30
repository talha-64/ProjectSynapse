import type { AssignedRoster, MyTeamOverview, Team } from "../types/auth";
import { ApiError, apiFetch, parseErrorMessage } from "./client";

export async function getMyTeamOverview(): Promise<MyTeamOverview> {
  const response = await apiFetch("/api/v1/teams/my");
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as MyTeamOverview;
}

export async function createStudentTeam(payload: {
  team_name: string;
  cohort?: string;
}): Promise<Team> {
  const response = await apiFetch("/api/v1/teams", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as Team;
}

export async function joinTeamByCode(joinCode: string): Promise<Team> {
  const response = await apiFetch("/api/v1/teams/join", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ join_code: joinCode }),
  });
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as Team;
}

export async function rotateTeamJoinCode(teamId: string): Promise<Team> {
  const response = await apiFetch(
    `/api/v1/teams/${encodeURIComponent(teamId)}/join-code/rotate`,
    { method: "POST" }
  );
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as Team;
}

export async function toggleTeamJoinCode(
  teamId: string,
  enabled: boolean
): Promise<Team> {
  const response = await apiFetch(
    `/api/v1/teams/${encodeURIComponent(teamId)}/join-code`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ enabled }),
    }
  );
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as Team;
}

export async function getSupervisorAssignedRoster(): Promise<AssignedRoster> {
  const response = await apiFetch("/api/v1/teams/assigned");
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as AssignedRoster;
}
