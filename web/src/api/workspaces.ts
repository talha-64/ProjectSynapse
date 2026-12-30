import type {
  WorkspaceListResponse,
  WorkspaceRBACResponse,
  WorkspaceSwitchResponse,
} from "../types/auth";
import { ApiError, apiFetch, parseErrorMessage } from "./client";

export async function listWorkspaces(): Promise<WorkspaceListResponse> {
  const response = await apiFetch("/api/v1/workspaces");
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as WorkspaceListResponse;
}

export async function switchWorkspace(
  workspaceId: string
): Promise<WorkspaceSwitchResponse> {
  const response = await apiFetch(
    `/api/v1/workspaces/${encodeURIComponent(workspaceId)}/switch`,
    { method: "POST" }
  );
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as WorkspaceSwitchResponse;
}

export async function getWorkspaceRBAC(): Promise<WorkspaceRBACResponse> {
  const response = await apiFetch("/api/v1/workspaces/current/rbac");
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as WorkspaceRBACResponse;
}

export async function updateWorkspaceSettings(payload: {
  max_upload_size_mb: number;
  min_similarity_score_pct: number;
  active_fyp_tenure?: string;
}): Promise<WorkspaceRBACResponse> {
  const response = await apiFetch("/api/v1/workspaces/current/settings", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as WorkspaceRBACResponse;
}
