import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Database,
  GitBranch,
  Layers,
  RefreshCw,
} from "lucide-react";
import {
  fetchLineageGraph,
  syncWorkspaceGraph,
  type GraphLineageResponse,
  type GraphProposalNode,
} from "../../api/graph";
import { ApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";

const DOMAIN_DOT_COLORS = [
  "bg-[#0f766e]",
  "bg-[#2563eb]",
  "bg-[#92400e]",
  "bg-[#065f46]",
  "bg-[#4b5563]",
];

interface PositionedNode {
  node: GraphProposalNode;
  x: number;
  y: number;
}

function truncateLabel(text: string, maxLen = 28): string {
  const clean = text.trim();
  if (clean.length <= maxLen) return clean;
  return `${clean.slice(0, maxLen - 1).trimEnd()}…`;
}

function buildGraphLayout(
  nodes: GraphProposalNode[],
  targetIds: Set<string>
): { positioned: PositionedNode[]; width: number; height: number } {
  const width = 760;
  if (nodes.length === 0) {
    return { positioned: [], width, height: 220 };
  }

  // Place primary / scoped proposals in upper rows and archive ancestors in lower rows
  const ancestors = nodes.filter(
    (n) => n.is_ancestor_only || targetIds.has(n.id)
  );
  const ancestorIdSet = new Set(ancestors.map((n) => n.id));
  const sources = nodes.filter((n) => !ancestorIdSet.has(n.id));

  const cols = 3;
  const xStep = width / (cols + 1);
  const positioned: PositionedNode[] = [];

  const placeGroup = (group: GraphProposalNode[], startY: number): number => {
    if (group.length === 0) return startY;
    const rows = Math.ceil(group.length / cols);
    group.forEach((node, idx) => {
      const row = Math.floor(idx / cols);
      const col = idx % cols;
      const itemsInRow = Math.min(cols, group.length - row * cols);
      const rowXStep = width / (itemsInRow + 1);
      positioned.push({
        node,
        x: Math.round(rowXStep * (col + 1)),
        y: startY + row * 96,
      });
    });
    return startY + rows * 96;
  };

  let nextY = 58;
  nextY = placeGroup(sources, nextY);
  if (sources.length > 0 && ancestors.length > 0) {
    nextY += 32;
  }
  nextY = placeGroup(ancestors, nextY);
  // Keep xStep referenced to avoid unused variable warning
  void xStep;

  return {
    positioned,
    width,
    height: Math.max(220, nextY + 24),
  };
}

export function KnowledgeGraphView() {
  const { activeWorkspace, activeRole } = useAuth();
  const isAdmin = activeRole === "tenant_admin";

  const [graph, setGraph] = useState<GraphLineageResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncFeedback, setSyncFeedback] = useState<string | null>(null);

  const loadGraph = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchLineageGraph();
      setGraph(data);
      setSelectedNodeId((prev) =>
        prev && data.nodes.some((n) => n.id === prev)
          ? prev
          : data.nodes[0]?.id ?? null
      );
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? err.message
          : "Failed to load lineage graph data.";
      setError(msg);
      setGraph(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadGraph();
  }, [activeWorkspace?.id, loadGraph]);

  const handleSync = async () => {
    setSyncing(true);
    setSyncFeedback(null);
    try {
      const res = await syncWorkspaceGraph();
      setSyncFeedback(res.message);
      await loadGraph();
    } catch (err) {
      setSyncFeedback(
        err instanceof ApiError ? err.message : "Failed to sync graph to Neo4j."
      );
    } finally {
      setSyncing(false);
    }
  };

  const targetIds = useMemo(
    () => new Set((graph?.edges ?? []).map((e) => e.target_proposal_id)),
    [graph?.edges]
  );

  const layout = useMemo(
    () => buildGraphLayout(graph?.nodes ?? [], targetIds),
    [graph?.nodes, targetIds]
  );

  const positionsById = useMemo(() => {
    const map = new Map<string, PositionedNode>();
    for (const item of layout.positioned) {
      map.set(item.node.id, item);
    }
    return map;
  }, [layout.positioned]);

  const selectedNode = useMemo(
    () => graph?.nodes.find((n) => n.id === selectedNodeId) ?? null,
    [graph?.nodes, selectedNodeId]
  );

  return (
    <section
      aria-label="Knowledge Graph & Idea Space"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1040px] flex-col gap-[20px]">
        {/* Header */}
        <div className="flex flex-col gap-[12px] sm:flex-row sm:items-end sm:justify-between">
          <div className="flex flex-col gap-[6px]">
            <p className="text-[12px] font-semibold leading-[20px] text-[#0f766e]">
              Neo4j Lineage &amp; Idea Space
            </p>
            <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827] lg:text-[28px]">
              Knowledge Graph &amp; Idea Space
            </h1>
            <p className="text-[13px] text-[#4b5563]">
              Explore verified project evolution chains (
              <code className="font-mono text-[#111827]">:EVOLVED_FROM</code>)
              and domain distribution across your permitted workspace scope.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-[8px]">
            <button
              type="button"
              onClick={() => void loadGraph()}
              disabled={loading}
              className="inline-flex items-center gap-[6px] rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] py-[7px] text-[12px] font-medium text-[#111827] transition-colors hover:bg-[#fafafa] disabled:opacity-50"
            >
              <RefreshCw
                className={`h-[14px] w-[14px] ${loading ? "animate-spin" : ""}`}
                strokeWidth={1.5}
              />
              Refresh
            </button>
            {isAdmin && (
              <button
                type="button"
                onClick={() => void handleSync()}
                disabled={syncing}
                className="inline-flex items-center gap-[6px] rounded-[6px] bg-[#2563eb] px-[12px] py-[7px] text-[12px] font-medium text-white transition-colors hover:bg-[#1d4ed8] disabled:opacity-50"
              >
                <Database className="h-[14px] w-[14px]" strokeWidth={1.5} />
                {syncing ? "Syncing..." : "Sync to Neo4j"}
              </button>
            )}
          </div>
        </div>

        {/* Status Banner */}
        {graph && (
          <div
            role="status"
            className={
              graph.neo4j_status === "connected"
                ? "flex items-start gap-[10px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#0f766e]"
                : "flex items-start gap-[10px] rounded-[6px] border border-[#fde68a] bg-[#fffbeb] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#92400e]"
            }
          >
            {graph.neo4j_status === "connected" ? (
              <CheckCircle2
                className="mt-[1px] h-[15px] w-[15px] shrink-0"
                strokeWidth={1.5}
              />
            ) : (
              <AlertTriangle
                className="mt-[1px] h-[15px] w-[15px] shrink-0"
                strokeWidth={1.5}
              />
            )}
            <span>
              <strong className="font-semibold">
                {graph.neo4j_status === "connected"
                  ? "Neo4j Live · Connected:"
                  : graph.neo4j_status === "unavailable"
                    ? "PostgreSQL Lineage Fallback · Neo4j Unavailable:"
                    : "PostgreSQL Lineage Fallback · Neo4j Disabled:"}
              </strong>{" "}
              {graph.neo4j_status === "connected"
                ? "Serving live tenant-scoped Cypher lineage projections."
                : graph.status_message ??
                  "Displaying live scoped lineage projected from PostgreSQL."}
            </span>
          </div>
        )}

        {syncFeedback && (
          <div className="rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] px-[12px] py-[8px] text-[12px] text-[#111827]">
            {syncFeedback}
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[12px] py-[10px] text-[12px] text-[#991b1b]"
          >
            {error}
          </div>
        )}

        {loading && !graph ? (
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] px-[16px] py-[28px] text-center text-[13px] text-[#4b5563]">
            Loading knowledge graph &amp; lineage...
          </div>
        ) : graph ? (
          <>
            {/* 4 Live KPI Cards */}
            <div className="grid grid-cols-2 gap-[12px] lg:grid-cols-4">
              <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
                <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
                  Proposal Nodes
                </p>
                <p className="mt-1 text-[22px] font-semibold tabular-nums text-[#111827]">
                  {graph.counts.proposal_nodes}
                </p>
              </div>
              <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
                <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
                  TechStack Nodes
                </p>
                <p className="mt-1 text-[22px] font-semibold tabular-nums text-[#111827]">
                  {graph.counts.tech_stack_nodes}
                </p>
              </div>
              <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
                <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
                  Domain Nodes
                </p>
                <p className="mt-1 text-[22px] font-semibold tabular-nums text-[#111827]">
                  {graph.counts.domain_nodes}
                </p>
              </div>
              <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
                <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
                  :EVOLVED_FROM Edges
                </p>
                <p className="mt-1 text-[22px] font-semibold tabular-nums text-[#0f766e]">
                  {graph.counts.evolved_from_edges}
                </p>
              </div>
            </div>

            {/* Interactive SVG Directed Lineage Canvas + Node Inspector */}
            <div className="grid grid-cols-1 gap-[16px] lg:grid-cols-[minmax(0,1fr)_300px]">
              <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-[#fafafa]">
                <div className="flex items-center justify-between border-b border-[#e5e7eb] bg-white px-[16px] py-[10px]">
                  <div className="flex items-center gap-[8px]">
                    <GitBranch
                      className="h-[15px] w-[15px] text-[#0f766e]"
                      strokeWidth={1.5}
                    />
                    <h2 className="text-[14px] font-semibold text-[#111827]">
                      Interactive Lineage Graph
                    </h2>
                  </div>
                  <span className="text-[11px] tabular-nums text-[#4b5563]">
                    {graph.nodes.length} nodes · {graph.edges.length} edges
                  </span>
                </div>

                {graph.nodes.length === 0 ? (
                  <div className="px-[20px] py-[40px] text-center text-[13px] text-[#4b5563]">
                    No extracted proposals are visible in your current scope yet.
                  </div>
                ) : (
                  <div className="overflow-x-auto p-[12px]">
                    <svg
                      role="img"
                      aria-label="Proposal lineage graph"
                      viewBox={`0 0 ${layout.width} ${layout.height}`}
                      className="h-auto w-full min-w-[540px]"
                    >
                      <defs>
                        <marker
                          id="lineage-arrow"
                          markerWidth="10"
                          markerHeight="7"
                          refX="9"
                          refY="3.5"
                          orient="auto"
                        >
                          <polygon points="0 0, 10 3.5, 0 7" fill="#0f766e" />
                        </marker>
                      </defs>

                      {/* Directed :EVOLVED_FROM edges */}
                      {graph.edges.map((edge) => {
                        const src = positionsById.get(edge.source_proposal_id);
                        const tgt = positionsById.get(edge.target_proposal_id);
                        if (!src || !tgt) return null;
                        return (
                          <g key={edge.id}>
                            <line
                              x1={src.x}
                              y1={src.y + 22}
                              x2={tgt.x}
                              y2={tgt.y - 24}
                              stroke="#0f766e"
                              strokeWidth="1.75"
                              markerEnd="url(#lineage-arrow)"
                            />
                          </g>
                        );
                      })}

                      {/* Proposal nodes */}
                      {layout.positioned.map(({ node, x, y }) => {
                        const isSelected = node.id === selectedNodeId;
                        const fill = node.is_ancestor_only
                          ? "#f0fdfa"
                          : "#ffffff";
                        const stroke = isSelected
                          ? "#2563eb"
                          : node.is_ancestor_only
                            ? "#99f6e4"
                            : "#e5e7eb";
                        return (
                          <g
                            key={node.id}
                            transform={`translate(${x - 95}, ${y - 22})`}
                            onClick={() => setSelectedNodeId(node.id)}
                            className="cursor-pointer"
                          >
                            <rect
                              width="190"
                              height="44"
                              rx="6"
                              fill={fill}
                              stroke={stroke}
                              strokeWidth={isSelected ? "2" : "1"}
                            />
                            <text
                              x="10"
                              y="18"
                              fill="#111827"
                              fontSize="11"
                              fontWeight="600"
                              fontFamily="Inter, sans-serif"
                            >
                              {truncateLabel(node.title, 24)}
                            </text>
                            <text
                              x="10"
                              y="33"
                              fill={node.is_ancestor_only ? "#0f766e" : "#4b5563"}
                              fontSize="10"
                              fontFamily="Inter, sans-serif"
                            >
                              {truncateLabel(
                                node.is_ancestor_only
                                  ? `Archive · ${node.domain}`
                                  : node.domain,
                                26
                              )}
                            </text>
                          </g>
                        );
                      })}
                    </svg>
                  </div>
                )}
              </div>

              {/* Node Inspector */}
              <div className="flex flex-col rounded-[8px] border border-[#e5e7eb] bg-white">
                <div className="border-b border-[#e5e7eb] px-[14px] py-[10px]">
                  <h2 className="text-[13px] font-semibold text-[#111827]">
                    Node Inspector
                  </h2>
                </div>
                {selectedNode ? (
                  <div className="flex flex-col gap-[12px] p-[14px] text-[12px]">
                    <div>
                      <div className="flex flex-wrap items-center gap-[6px]">
                        <span className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[6px] py-[2px] text-[11px] font-medium text-[#4b5563]">
                          {selectedNode.domain}
                        </span>
                        {selectedNode.is_ancestor_only && (
                          <span className="rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[6px] py-[2px] text-[11px] font-medium text-[#0f766e]">
                            Archive Ancestor
                          </span>
                        )}
                      </div>
                      <h3 className="mt-2 text-[14px] font-semibold leading-[20px] text-[#111827]">
                        {selectedNode.title}
                      </h3>
                    </div>

                    {!selectedNode.is_ancestor_only && (
                      <div className="space-y-[6px] border-t border-[#e5e7eb] pt-[10px] text-[#4b5563]">
                        {selectedNode.team_name && (
                          <p>
                            <span className="font-medium text-[#111827]">
                              Team:
                            </span>{" "}
                            {selectedNode.team_name}
                          </p>
                        )}
                        {selectedNode.uploaded_by_name && (
                          <p>
                            <span className="font-medium text-[#111827]">
                              Uploaded by:
                            </span>{" "}
                            {selectedNode.uploaded_by_name}
                          </p>
                        )}
                        {selectedNode.supervisor_name && (
                          <p>
                            <span className="font-medium text-[#111827]">
                              Supervisor:
                            </span>{" "}
                            {selectedNode.supervisor_name}
                          </p>
                        )}
                      </div>
                    )}

                    <div className="border-t border-[#e5e7eb] pt-[10px]">
                      <p className="text-[11px] font-semibold uppercase tracking-[0.05em] text-[#4b5563]">
                        Tech Stack
                      </p>
                      {selectedNode.tech_stack.length > 0 ? (
                        <div className="mt-1.5 flex flex-wrap gap-[6px]">
                          {selectedNode.tech_stack.map((tech) => (
                            <span
                              key={tech}
                              className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[6px] py-[2px] text-[11px] font-medium text-[#111827]"
                            >
                              {tech}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <p className="mt-1 text-[#4b5563]">None extracted</p>
                      )}
                    </div>
                  </div>
                ) : (
                  <div className="p-[14px] text-[12px] text-[#4b5563]">
                    Select a proposal node on the graph to inspect its metadata
                    and tech stack.
                  </div>
                )}
              </div>
            </div>

            {/* Directed Project Lineage Table */}
            <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
              <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
                <h2 className="text-[14px] font-semibold text-[#111827]">
                  Directed Project Lineage (:EVOLVED_FROM)
                </h2>
              </div>
              {graph.edges.length === 0 ? (
                <div className="px-[16px] py-[24px] text-center text-[13px] text-[#4b5563]">
                  No verified <code className="font-mono text-[#111827]">:EVOLVED_FROM</code>{" "}
                  lineage edges in your scope yet. Evaluators can mark valid
                  evolutions in Novelty &amp; Similarity.
                </div>
              ) : (
                <div className="divide-y divide-[#e5e7eb]">
                  {graph.edges.map((edge) => (
                    <div
                      key={edge.id}
                      className="flex flex-col gap-[8px] px-[16px] py-[12px] sm:flex-row sm:items-center sm:justify-between"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="text-[13px] font-semibold text-[#111827]">
                          {edge.source_title}{" "}
                          <span className="rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[6px] py-[1px] font-mono text-[11px] font-medium text-[#0f766e]">
                            {edge.relationship}
                          </span>{" "}
                          <span className="font-medium text-[#4b5563]">
                            {edge.target_title}
                          </span>
                        </p>
                        {edge.verdict_note && (
                          <p className="mt-1 text-[12px] text-[#4b5563]">
                            {edge.verdict_note}
                          </p>
                        )}
                        <div className="mt-1.5 flex flex-wrap items-center gap-[6px]">
                          {edge.shared_stack.map((tech) => (
                            <span
                              key={tech}
                              className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[6px] py-[2px] text-[11px] font-medium text-[#111827]"
                            >
                              {tech}
                            </span>
                          ))}
                          {edge.decided_by_name && (
                            <span className="text-[11px] text-[#4b5563]">
                              Verified by {edge.decided_by_name}
                            </span>
                          )}
                        </div>
                      </div>
                      <span className="shrink-0 text-[12px] font-medium tabular-nums text-[#4b5563]">
                        Composite {(edge.composite_score * 100).toFixed(1)}%
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Domain Distribution Cards */}
            <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[18px]">
              <div className="flex items-center gap-[8px]">
                <Layers
                  className="h-[15px] w-[15px] text-[#4b5563]"
                  strokeWidth={1.5}
                />
                <h2 className="text-[14px] font-semibold text-[#111827]">
                  Domain Distribution
                </h2>
              </div>
              {graph.domains.length === 0 ? (
                <p className="mt-3 text-[12px] text-[#4b5563]">
                  Domain buckets will appear once proposals are extracted.
                </p>
              ) : (
                <div className="mt-3 grid grid-cols-1 gap-[10px] sm:grid-cols-2 lg:grid-cols-4">
                  {graph.domains.map((bucket, idx) => (
                    <div
                      key={bucket.domain}
                      className="flex items-center gap-[8px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] py-[8px]"
                    >
                      <span
                        aria-hidden="true"
                        className={`h-[10px] w-[10px] shrink-0 rounded-full ${
                          DOMAIN_DOT_COLORS[idx % DOMAIN_DOT_COLORS.length]
                        }`}
                      />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-[12px] font-medium text-[#111827]">
                          {bucket.domain}
                        </p>
                        <p className="text-[11px] tabular-nums text-[#4b5563]">
                          {bucket.proposal_count}{" "}
                          {bucket.proposal_count === 1 ? "proposal" : "proposals"}
                        </p>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        ) : null}
      </div>
    </section>
  );
}
