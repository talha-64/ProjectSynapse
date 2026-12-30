export type WorkspaceRole =
  | "student_submitter"
  | "supervisor"
  | "faculty_evaluator"
  | "tenant_admin";

export type ProvisionableStaffRole = "supervisor" | "faculty_evaluator";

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
  must_change_password: boolean;
  created_at: string;
}

export interface WorkspaceSummary {
  id: string;
  slug: string;
  name: string;
  description: string;
  role: WorkspaceRole;
  is_convener: boolean;
  registration_id: string | null;
  proposal_count: number;
  isolation_enforced: boolean;
  max_upload_size_mb: number;
  min_similarity_score_pct: number;
  min_team_size: number;
  max_team_size: number;
  active_fyp_tenure?: string;
  allow_upload_without_supervisor?: boolean;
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
  is_convener: boolean;
}

export interface MeResponse {
  user: UserProfile;
  workspaces: WorkspaceSummary[];
  active_workspace: WorkspaceSummary | null;
  active_role: WorkspaceRole | null;
  is_convener: boolean;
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
  is_convener: boolean;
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
  min_team_size: number;
  max_team_size: number;
  active_fyp_tenure?: string;
}

export interface WorkspaceRBACResponse {
  workspace: WorkspaceSummary;
  active_role: WorkspaceRole;
  is_convener: boolean;
  can_manage_settings: boolean;
  permissions: RolePermissionRow[];
  scope_rules: string[];
  settings: TenantSettings;
}

export type TeamStatus = "forming" | "awaiting_supervisor" | "active" | "archived";
export type TeamInviteStatus = "accepted" | "pending" | "declined" | "revoked";

export interface TeamMember {
  id: string;
  user_id: string | null;
  full_name: string | null;
  email: string;
  registration_id: string | null;
  role_in_team: "lead" | "member";
  invite_status: TeamInviteStatus;
  is_current_user: boolean;
}

export interface Team {
  id: string;
  workspace_id: string;
  team_name: string;
  cohort: string;
  group_number?: number;
  group_label?: string;
  lead_user_id: string;
  supervisor_user_id: string | null;
  supervisor_name: string | null;
  status: TeamStatus;
  join_code: string;
  join_code_enabled: boolean;
  join_code_rotated_at: string | null;
  is_lead: boolean;
  accepted_member_count: number;
  min_team_size: number;
  max_team_size: number;
  can_invite_more: boolean;
  upload_unlocked: boolean;
  members: TeamMember[];
  created_at: string;
}

export interface MyTeamOverview {
  team: Team | null;
  min_team_size: number;
  max_team_size: number;
  max_upload_size_mb: number;
  allow_upload_without_supervisor?: boolean;
  active_fyp_tenure?: string;
}

export interface AssignedStudentItem {
  user_id: string;
  full_name: string;
  email: string;
  registration_id: string | null;
  team_id: string;
  team_name: string;
  team_group_number?: number;
  team_group_label?: string;
  team_status: TeamStatus;
  role_in_team: "lead" | "member";
}

export interface AssignedRoster {
  teams: Team[];
  students: AssignedStudentItem[];
}

export interface StaffAccount {
  user_id: string;
  full_name: string;
  email: string;
  role: WorkspaceRole;
  is_convener: boolean;
  invite_status: string;
  credentials_status: string;
  must_change_password: boolean;
  created_at: string;
}

export interface ProvisionStaffResponse {
  staff: StaffAccount;
  temporary_password: string;
}

export interface CohortIdSeries {
  id: string;
  workspace_id: string;
  cohort: string;
  prefix: string;
  next_sequence: number;
  zero_pad_width: number;
  auto_assign_enabled: boolean;
  next_preview: string;
  updated_at: string;
}

export interface GovernanceTeamItem {
  id: string;
  team_name: string;
  cohort: string;
  group_number?: number;
  group_label?: string;
  lead_name: string | null;
  status: TeamStatus;
  member_count: number;
  max_team_size: number;
  join_code: string;
  join_code_enabled: boolean;
  supervisor_user_id: string | null;
  supervisor_name: string | null;
}

export interface GovernanceSupervisorOption {
  user_id: string;
  full_name: string;
  email: string;
}

export interface GovernanceStudentItem {
  user_id: string;
  full_name: string;
  email: string;
  registration_id: string | null;
  team_id: string | null;
  team_name: string | null;
  team_group_number?: number | null;
  team_group_label?: string | null;
  team_status: TeamStatus | null;
  role_in_team: string | null;
  supervisor_user_id: string | null;
  supervisor_name: string | null;
}

export interface GovernanceOverview {
  can_edit: boolean;
  can_manage_ids?: boolean;
  active_role: WorkspaceRole;
  is_convener: boolean;
  active_fyp_tenure?: string;
  active_id_series?: CohortIdSeries | null;
  teams: GovernanceTeamItem[];
  supervisors: GovernanceSupervisorOption[];
  students: GovernanceStudentItem[];
}
