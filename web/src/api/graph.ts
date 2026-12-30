import { ApiError, apiFetch, parseErrorMessage } from "./client";

async function requestJson<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  const response = await apiFetch(path, init);
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as T;
}

export interface GraphProposalNode {
  id: string;
  title: string;
  domain: string;
  team_id: string | null;
  team_name: string | null;
  uploaded_by_name: string | null;
  supervisor_name: string | null;
  tech_stack: string[];
  is_ancestor_only: boolean;
  created_at: string | null;
}

export interface GraphLineageEdge {
  id: string;
  source_proposal_id: string;
  source_title: string;
  target_proposal_id: string;
  target_title: string;
  relationship: ":EVOLVED_FROM";
  composite_score: number;
  shared_stack: string[];
  verdict_note: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
}

export interface GraphDomainBucket {
  domain: string;
  proposal_count: number;
}

export interface GraphSummaryCounts {
  proposal_nodes: number;
  team_nodes: number;
  tech_stack_nodes: number;
  domain_nodes: number;
  evolved_from_edges: number;
}

export interface GraphLineageResponse {
  workspace_id: string;
  graph_source: "neo4j" | "postgres_fallback";
  neo4j_enabled: boolean;
  neo4j_status: "connected" | "disabled" | "unavailable";
  status_message: string | null;
  counts: GraphSummaryCounts;
  nodes: GraphProposalNode[];
  edges: GraphLineageEdge[];
  domains: GraphDomainBucket[];
}

export interface GraphSyncResponse {
  neo4j_status: "connected" | "disabled" | "unavailable";
  synced_proposals: number;
  synced_edges: number;
  message: string;
}

export async function fetchLineageGraph(): Promise<GraphLineageResponse> {
  return requestJson<GraphLineageResponse>("/api/v1/graph/lineage");
}

export async function syncWorkspaceGraph(): Promise<GraphSyncResponse> {
  return requestJson<GraphSyncResponse>("/api/v1/graph/sync", {
    method: "POST",
  });
}
