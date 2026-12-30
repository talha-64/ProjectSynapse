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

export type SimilarityAssessment =
  | "distinct"
  | "evolved_lineage"
  | "duplicate_overlap"
  | "overlap_flag";

export interface SnippetComparison {
  source_problem_excerpt: string;
  target_problem_excerpt: string;
  source_solution_excerpt: string;
  target_solution_excerpt: string;
  shared_phrases: string[];
  shared_concepts?: string[];
  shared_tools?: string[];
  shared_datasets?: string[];
}

export type FactorKey =
  | "semantic"
  | "problem_statement"
  | "proposed_solution"
  | "objectives"
  | "research_questions"
  | "key_features"
  | "architecture"
  | "tech_stack"
  | "datasets_inputs"
  | "graph_lineage";

export type FactorScores = Record<FactorKey, number | null>;

export interface SimilarityMatchItem {
  id: string;
  run_id: string;
  source_proposal_id: string;
  target_proposal_id: string;
  target_title: string;
  target_domain: string;
  target_cohort: string;
  target_code: string;
  composite_score: number;
  semantic_score: number;
  problem_score: number;
  architecture_score: number;
  tech_stack_score: number;
  graph_lineage_score: number;
  factor_scores?: FactorScores;
  assessment: SimilarityAssessment;
  verdict_note: string | null;
  decided_by_user_id: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
  calibration_version: number;
  snippets: SnippetComparison;
}

export interface SimilarityReport {
  proposal_id: string;
  proposal_title: string;
  proposal_domain: string;
  uploaded_by_name?: string | null;
  team_id?: string | null;
  team_name?: string | null;
  team_group_label?: string | null;
  supervisor_name?: string | null;
  status: "completed" | "pending";
  run_id: string | null;
  calibration_version: number;
  min_similarity_score_pct: number;
  overall_novelty_score: number;
  max_archive_overlap: number;
  max_semantic_score: number;
  max_arch_stack_overlap: number;
  candidate_count: number;
  is_stale: boolean;
  created_at: string | null;
  updated_at?: string | null;
  auto_refreshed?: boolean;
  matches: SimilarityMatchItem[];
}

export interface CalibrationWeights {
  semantic: number;
  problem_statement: number;
  proposed_solution: number;
  objectives: number;
  research_questions: number;
  key_features: number;
  architecture: number;
  tech_stack: number;
  datasets_inputs: number;
  graph_lineage: number;
}

export interface CalibrationConfig {
  workspace_id: string;
  active_weights: CalibrationWeights;
  draft_weights: CalibrationWeights;
  version: number;
  replay_pending: boolean;
  graph_lineage_locked: boolean;
  graph_lineage_note: string;
  tech_stack_note: string;
  flagged_count_current: number;
  flagged_count_draft_estimate: number;
  updated_at: string;
}

export interface CalibrationApplyResponse {
  config: CalibrationConfig;
  replayed_proposals: number;
}

export async function fetchProposalSimilarity(
  proposalId: string,
  autoCompute = true
): Promise<SimilarityReport> {
  return requestJson<SimilarityReport>(
    `/api/v1/similarity/proposals/${encodeURIComponent(
      proposalId
    )}?auto_compute=${autoCompute ? "true" : "false"}`
  );
}

export async function runProposalSimilarity(
  proposalId: string
): Promise<SimilarityReport> {
  return requestJson<SimilarityReport>(
    `/api/v1/similarity/proposals/${encodeURIComponent(proposalId)}/run`,
    { method: "POST" }
  );
}

export async function updateMatchVerdict(
  matchId: string,
  payload: {
    assessment: "evolved_lineage" | "duplicate_overlap" | "distinct";
    verdict_note?: string;
  }
): Promise<SimilarityMatchItem> {
  return requestJson<SimilarityMatchItem>(
    `/api/v1/similarity/matches/${encodeURIComponent(matchId)}/verdict`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
}

export async function fetchCalibrationConfig(): Promise<CalibrationConfig> {
  return requestJson<CalibrationConfig>("/api/v1/workspaces/current/calibration");
}

export async function updateCalibrationDraft(
  weights: CalibrationWeights
): Promise<CalibrationConfig> {
  return requestJson<CalibrationConfig>(
    "/api/v1/workspaces/current/calibration/draft",
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(weights),
    }
  );
}

export async function applyCalibrationWeights(): Promise<CalibrationApplyResponse> {
  return requestJson<CalibrationApplyResponse>(
    "/api/v1/workspaces/current/calibration/apply",
    {
      method: "POST",
    }
  );
}
