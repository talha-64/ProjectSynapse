export type ProposalStatus = "UPLOADED" | "PARSING" | "DNA_EXTRACTED" | "FAILED";

export interface AuthorInfo {
  name: string;
  identifier: string | null;
}

export interface ExtractionMetadata {
  extractor_provider: string;
  extractor_model: string;
  schema_version: string;
  extracted_at: string;
  source_page_count: number;
  detected_sections: string[];
  skipped_boilerplate_pages: number[];
  warnings: string[];
}

export interface ProposalDNA {
  title: string;
  authors: AuthorInfo[];
  supervisor: string | null;
  session_or_term: string | null;
  domain: string;
  problem_statement: string;
  proposed_solution: string;
  research_questions: string[];
  objectives: string[];
  key_features: string[];
  tech_stack: string[];
  datasets_or_inputs: string[];
  architecture_summary: string;
  extraction_metadata: ExtractionMetadata;
}

export interface ProposalSummary {
  id: string;
  tenant_id: string;
  uploaded_by: string;
  uploaded_by_name?: string | null;
  team_id?: string | null;
  team_name?: string | null;
  team_group_label?: string | null;
  supervisor_name?: string | null;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  sha256_hash: string;
  status: ProposalStatus;
  error_message: string | null;
  page_count: number | null;
  title: string | null;
  domain: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProposalDetail extends ProposalSummary {
  storage_key: string;
  dna: ProposalDNA | null;
}

export interface ProposalListResponse {
  items: ProposalSummary[];
  total: number;
  limit: number;
  offset: number;
}
