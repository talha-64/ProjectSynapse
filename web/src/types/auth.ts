export type WorkspaceRole =
  | "student_submitter"
  | "supervisor"
  | "faculty_evaluator"
  | "tenant_admin";

export type SelfRegisterRole =
  | "student_submitter"
  | "supervisor"
  | "faculty_evaluator";

export const ROLE_LABELS: Record<WorkspaceRole, string> = {
  student_submitter: "Student Submitter",
  supervisor: "Supervisor",
  faculty_evaluator: "Faculty Evaluator",
  tenant_admin: "Tenant Admin",
};

export function formatRoleLabel(role: WorkspaceRole | null | undefined): string {
  if (!role) return "Member";
  return ROLE_LABELS[role] ?? role;
}

export function canSubmitProposals(role: WorkspaceRole | null | undefined): boolean {
  return role === "student_submitter" || role === "tenant_admin";
}

export function canManageSettings(role: WorkspaceRole | null | undefined): boolean {
  return role === "tenant_admin";
}

export interface UserProfile {
  id: string;
  email: string;
  full_name: string;
  registration_id: string | null;
  is_active: boolean;
  created_at: string;
}

export interface WorkspaceSummary {
  id: string;
  slug: string;
  name: string;
  description: string;
  role: WorkspaceRole;
  proposal_count: number;
  isolation_enforced: boolean;
  max_upload_size_mb: number;
  min_similarity_score_pct: number;
}

export interface AuthTokenResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
  user: UserProfile;
  workspaces: WorkspaceSummary[];
  active_workspace: WorkspaceSummary | null;
  active_role: WorkspaceRole | null;
}

export interface MeResponse {
  user: UserProfile;
  workspaces: WorkspaceSummary[];
  active_workspace: WorkspaceSummary | null;
  active_role: WorkspaceRole | null;
}

export interface WorkspaceListResponse {
  items: WorkspaceSummary[];
  total: number;
}

export interface WorkspaceSwitchResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  active_workspace: WorkspaceSummary;
  active_role: WorkspaceRole;
}

export interface RolePermissionRow {
  key: string;
  label: string;
  student_submitter: string | null;
  supervisor: string | null;
  faculty_evaluator: string | null;
  tenant_admin: string | null;
}

export interface TenantSettings {
  isolation_enforced: boolean;
  max_upload_size_mb: number;
  min_similarity_score_pct: number;
}

export interface WorkspaceRBACResponse {
  workspace: WorkspaceSummary;
  active_role: WorkspaceRole;
  can_manage_settings: boolean;
  permissions: RolePermissionRow[];
  settings: TenantSettings;
}
