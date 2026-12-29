import type { WorkspaceRole } from "./auth";

export type WorkspaceRouteId =
  | "home"
  | "proposals"
  | "novelty"
  | "knowledge-graph"
  | "clearance"
  | "live-review"
  | "audit"
  | "governance"
  | "staff-provisioning"
  | "settings";

export type AuthRouteId =
  | "sign-in"
  | "sign-up"
  | "reset-password"
  | "first-login-password";

export type AppRouteId = WorkspaceRouteId | AuthRouteId | "workspaces";

export interface WorkspaceRouteMeta {
  id: WorkspaceRouteId;
  hash: string;
  label: string;
  title: string;
  sliceLabel: string;
}

export const WORKSPACE_ROUTES: WorkspaceRouteMeta[] = [
  {
    id: "home",
    hash: "#/home",
    label: "Home",
    title: "Workspace Home",
    sliceLabel: "Overview",
  },
  {
    id: "proposals",
    hash: "#/proposals",
    label: "Proposals",
    title: "Proposal Ingestion & DNA Inspector",
    sliceLabel: "Feature Slice 1 · Live",
  },
  {
    id: "novelty",
    hash: "#/novelty",
    label: "Novelty & Similarity",
    title: "Novelty & Multi-Factor Similarity",
    sliceLabel: "Slice 2 Preview · Pending Backend Wiring",
  },
  {
    id: "knowledge-graph",
    hash: "#/knowledge-graph",
    label: "Knowledge Graph & Idea Space",
    title: "Knowledge Graph & Idea Space",
    sliceLabel: "Slice 3 Preview · Pending Backend Wiring",
  },
  {
    id: "clearance",
    hash: "#/clearance",
    label: "Pitch & IP Clearance",
    title: "Pitch Reservation & IP Clearance",
    sliceLabel: "Slice 4 Preview · Pending Backend Wiring",
  },
  {
    id: "live-review",
    hash: "#/live-review",
    label: "Live Review & Calibration",
    title: "Live Review & Active Learning Calibration",
    sliceLabel: "Slice 5 Preview · Pending Backend Wiring",
  },
  {
    id: "audit",
    hash: "#/audit",
    label: "Audit & Benchmarks",
    title: "Audit Log & Pipeline Benchmarks",
    sliceLabel: "Slice 6 Preview · Pending Backend Wiring",
  },
  {
    id: "governance",
    hash: "#/governance",
    label: "Governance",
    title: "Convener Allocation & Registration IDs",
    sliceLabel: "Governance",
  },
  {
    id: "staff-provisioning",
    hash: "#/staff-provisioning",
    label: "Staff Provisioning",
    title: "Staff Provisioning",
    sliceLabel: "Tenant administration",
  },
  {
    id: "settings",
    hash: "#/settings",
    label: "Settings",
    title: "Tenant & RBAC Settings",
    sliceLabel: "Tenant administration",
  },
];

const ROLE_ALLOWED_ROUTES: Record<WorkspaceRole, WorkspaceRouteId[]> = {
  student_submitter: [
    "home",
    "proposals",
    "novelty",
    "knowledge-graph",
    "clearance",
    "settings",
  ],
  supervisor: [
    "home",
    "proposals",
    "novelty",
    "knowledge-graph",
    "clearance",
    "live-review",
    "settings",
  ],
  faculty_evaluator: [
    "home",
    "proposals",
    "novelty",
    "knowledge-graph",
    "clearance",
    "live-review",
    "audit",
    "governance",
    "settings",
  ],
  tenant_admin: [
    "home",
    "proposals",
    "novelty",
    "knowledge-graph",
    "clearance",
    "live-review",
    "audit",
    "governance",
    "staff-provisioning",
    "settings",
  ],
};

export function getAllowedRoutesForRole(
  role: WorkspaceRole | null | undefined
): WorkspaceRouteMeta[] {
  if (!role) return [];
  const allowedIds = new Set(ROLE_ALLOWED_ROUTES[role] ?? []);
  return WORKSPACE_ROUTES.filter((r) => allowedIds.has(r.id)).map((r) => {
    if (role === "supervisor" && r.id === "live-review") {
      return { ...r, label: "Live Review" };
    }
    return r;
  });
}

export function isRouteAllowedForRole(
  routeId: WorkspaceRouteId,
  role: WorkspaceRole | null | undefined
): boolean {
  if (!role) return false;
  return (ROLE_ALLOWED_ROUTES[role] ?? []).includes(routeId);
}

const ROUTE_BY_ID: Record<WorkspaceRouteId, WorkspaceRouteMeta> =
  WORKSPACE_ROUTES.reduce(
    (acc, route) => {
      acc[route.id] = route;
      return acc;
    },
    {} as Record<WorkspaceRouteId, WorkspaceRouteMeta>
  );

export function getRouteMeta(routeId: WorkspaceRouteId): WorkspaceRouteMeta {
  return ROUTE_BY_ID[routeId] ?? ROUTE_BY_ID.home;
}

export function routeToHash(routeId: AppRouteId): string {
  if (
    routeId === "sign-in" ||
    routeId === "sign-up" ||
    routeId === "reset-password" ||
    routeId === "first-login-password" ||
    routeId === "workspaces"
  ) {
    return `#/${routeId}`;
  }
  return getRouteMeta(routeId).hash;
}

export function isAuthRoute(routeId: AppRouteId): routeId is AuthRouteId {
  return (
    routeId === "sign-in" ||
    routeId === "sign-up" ||
    routeId === "reset-password" ||
    routeId === "first-login-password"
  );
}

export function parseHashRoute(hash: string): {
  route: AppRouteId;
  query: URLSearchParams;
} {
  const withoutHash = hash.replace(/^#\/?/, "");
  const [rawPath, rawQuery = ""] = withoutHash.split("?");
  const normalized = rawPath.trim().toLowerCase();
  const query = new URLSearchParams(rawQuery);

  if (
    normalized === "sign-in" ||
    normalized === "sign-up" ||
    normalized === "reset-password" ||
    normalized === "first-login-password" ||
    normalized === "workspaces"
  ) {
    return { route: normalized, query };
  }

  const match = WORKSPACE_ROUTES.find((route) => route.id === normalized);
  return { route: match ? match.id : "home", query };
}
