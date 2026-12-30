import type {
  ProposalDetail,
  ProposalListResponse,
} from "../types/proposal";
import { ApiError, apiFetch, parseErrorMessage } from "./client";

export async function ingestProposal(file: File): Promise<ProposalDetail> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await apiFetch("/api/v1/proposals/ingest", {
    method: "POST",
    body: formData,
    timeoutMs: 90000,
  });

  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as ProposalDetail;
}

export async function listProposals(
  limit = 30
): Promise<ProposalListResponse> {
  const response = await apiFetch(`/api/v1/proposals?limit=${limit}`);

  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as ProposalListResponse;
}

export async function getProposal(
  proposalId: string
): Promise<ProposalDetail> {
  const response = await apiFetch(
    `/api/v1/proposals/${encodeURIComponent(proposalId)}`
  );

  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as ProposalDetail;
}

export interface ProposalDeleteResponse {
  deleted_proposal_id: string;
  refreshed_peer_count: number;
  storage_deleted: boolean;
  graph_deleted: boolean;
}

export async function deleteProposal(
  proposalId: string,
  reason?: string
): Promise<ProposalDeleteResponse> {
  const qs = reason?.trim()
    ? `?reason=${encodeURIComponent(reason.trim())}`
    : "";
  const response = await apiFetch(
    `/api/v1/proposals/${encodeURIComponent(proposalId)}${qs}`,
    { method: "DELETE" }
  );

  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as ProposalDeleteResponse;
}
