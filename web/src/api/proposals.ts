import type {
  ProposalDetail,
  ProposalListResponse,
} from "../types/proposal";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: string };
    if (data?.detail) {
      return data.detail;
    }
  } catch {
    // Ignore JSON parse errors for non-JSON responses.
  }
  return `Request failed with status ${response.status}`;
}

export async function ingestProposal(
  file: File,
  tenantId: string
): Promise<ProposalDetail> {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/api/v1/proposals/ingest`, {
    method: "POST",
    headers: {
      "X-Tenant-ID": tenantId,
    },
    body: formData,
  });

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
  return (await response.json()) as ProposalDetail;
}

export async function listProposals(
  tenantId: string,
  limit = 30
): Promise<ProposalListResponse> {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/proposals?limit=${limit}`,
    {
      headers: {
        "X-Tenant-ID": tenantId,
      },
    }
  );

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
  return (await response.json()) as ProposalListResponse;
}

export async function getProposal(
  proposalId: string,
  tenantId: string
): Promise<ProposalDetail> {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/proposals/${encodeURIComponent(proposalId)}`,
    {
      headers: {
        "X-Tenant-ID": tenantId,
      },
    }
  );

  if (!response.ok) {
    throw new Error(await parseErrorMessage(response));
  }
  return (await response.json()) as ProposalDetail;
}
