export type WorkspaceRouteId =
  | "proposals"
  | "novelty"
  | "knowledge-graph"
  | "clearance"
  | "live-review"
  | "audit"
  | "settings";

export interface WorkspaceRouteMeta {
  id: WorkspaceRouteId;
  hash: string;
  label: string;
  title: string;
  sliceLabel: string;
}

export const WORKSPACE_ROUTES: WorkspaceRouteMeta[] = [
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
    id: "settings",
    hash: "#/settings",
    label: "Settings",
    title: "Workspace Settings & Runtime Status",
    sliceLabel: "Workspace Configuration",
  },
];

const ROUTE_BY_ID: Record<WorkspaceRouteId, WorkspaceRouteMeta> =
  WORKSPACE_ROUTES.reduce(
    (acc, route) => {
      acc[route.id] = route;
      return acc;
    },
    {} as Record<WorkspaceRouteId, WorkspaceRouteMeta>
  );

export function getRouteMeta(routeId: WorkspaceRouteId): WorkspaceRouteMeta {
  return ROUTE_BY_ID[routeId] ?? ROUTE_BY_ID.proposals;
}

export function routeToHash(routeId: WorkspaceRouteId): string {
  return getRouteMeta(routeId).hash;
}

export function parseHashRoute(hash: string): WorkspaceRouteId {
  const normalized = hash.replace(/^#\/?/, "").trim().toLowerCase();
  const match = WORKSPACE_ROUTES.find((route) => route.id === normalized);
  return match ? match.id : "proposals";
}
