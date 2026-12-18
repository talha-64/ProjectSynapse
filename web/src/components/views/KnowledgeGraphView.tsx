import infoTealIcon from "../../assets/figma/info-teal.svg";

interface LineageEdgeFixture {
  id: string;
  source: string;
  relationship: ":EVOLVED_FROM";
  target: string;
  sharedStack: string[];
  confidence: string;
}

const LINEAGE_EDGES: LineageEdgeFixture[] = [
  {
    id: "edge-1",
    source: "FYP-2026-014 · Project Synapse",
    relationship: ":EVOLVED_FROM",
    target: "FYP-2024-088 · Academic Plagiarism & Topic Graph",
    sharedStack: ["FastAPI", "PostgreSQL", "Neo4j"],
    confidence: "0.84",
  },
  {
    id: "edge-2",
    source: "FYP-2026-019 · CampusFlow",
    relationship: ":EVOLVED_FROM",
    target: "FYP-2023-042 · UniSchedule Assistant",
    sharedStack: ["React", "PostgreSQL"],
    confidence: "0.76",
  },
  {
    id: "edge-3",
    source: "FYP-2026-022 · GridSight",
    relationship: ":EVOLVED_FROM",
    target: "FYP-2025-011 · SmartMeter Anomaly Detector",
    sharedStack: ["Python", "PyTorch"],
    confidence: "0.79",
  },
];

const UMAP_CLUSTERS = [
  { name: "EdTech & Academic Intelligence", count: 14, color: "bg-[#0f766e]" },
  { name: "Legal & Civic NLP", count: 9, color: "bg-[#2563eb]" },
  { name: "Energy & IoT Telemetry", count: 11, color: "bg-[#92400e]" },
  { name: "Healthcare Diagnostics", count: 8, color: "bg-[#065f46]" },
];

export function KnowledgeGraphView() {
  return (
    <section
      aria-label="Knowledge Graph & Idea Space"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1040px] flex-col gap-[20px]">
        <div className="flex flex-col gap-[6px]">
          <p className="text-[12px] font-semibold leading-[20px] text-[#0f766e]">
            Neo4j Lineage &amp; Idea Space
          </p>
          <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827] lg:text-[28px]">
            Knowledge Graph &amp; Idea Space
          </h1>
          <p className="text-[13px] text-[#4b5563]">
            Explore project evolution chains (<code className="font-mono text-[#111827]">:EVOLVED_FROM</code>)
            and UMAP semantic idea-space clusters across department archives.
          </p>
        </div>

        <div className="flex items-start gap-[10px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#0f766e]">
          <img
            src={infoTealIcon}
            alt=""
            aria-hidden="true"
            className="mt-[1px] h-[15px] w-[15px] shrink-0"
          />
          <span>
            <strong className="font-semibold">
              Slice 3 Preview · Pending Backend Wiring:
            </strong>{" "}
            Showing Neo4j graph summary fixtures and UMAP cluster layout slot.
            Interactive D3.js force-directed graph and live Cypher queries wire
            in Feature Slice 3.
          </span>
        </div>

        {/* Graph Node / Edge Summary */}
        <div className="grid grid-cols-2 gap-[12px] lg:grid-cols-4">
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              Project Nodes
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#111827]">42</p>
          </div>
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              TechStack Nodes
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#111827]">28</p>
          </div>
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              Domain Nodes
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#111827]">7</p>
          </div>
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              :EVOLVED_FROM Edges
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#0f766e]">19</p>
          </div>
        </div>

        {/* Lineage Table */}
        <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
          <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Directed Project Lineage (:EVOLVED_FROM)
            </h2>
          </div>
          <div className="divide-y divide-[#e5e7eb]">
            {LINEAGE_EDGES.map((edge) => (
              <div
                key={edge.id}
                className="flex flex-col gap-[8px] px-[16px] py-[12px] sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0 flex-1">
                  <p className="text-[13px] font-semibold text-[#111827]">
                    {edge.source}{" "}
                    <span className="rounded-[4px] bg-[#f0fdfa] px-[6px] py-[1px] font-mono text-[11px] font-medium text-[#0f766e]">
                      {edge.relationship}
                    </span>{" "}
                    <span className="font-medium text-[#4b5563]">
                      {edge.target}
                    </span>
                  </p>
                  <div className="mt-1.5 flex flex-wrap gap-[6px]">
                    {edge.sharedStack.map((tech) => (
                      <span
                        key={tech}
                        className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[6px] py-[2px] text-[11px] font-medium text-[#111827]"
                      >
                        {tech}
                      </span>
                    ))}
                  </div>
                </div>
                <span className="shrink-0 text-[12px] font-medium text-[#4b5563]">
                  Confidence {edge.confidence}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* UMAP Idea-Space Placeholder Card */}
        <div className="rounded-[8px] border border-dashed border-[#c7cdd6] bg-[#fafafa] p-[20px]">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-[14px] font-semibold text-[#111827]">
                UMAP 2D Idea-Space Map (D3.js Canvas Slot)
              </h2>
              <p className="mt-0.5 text-[12px] text-[#4b5563]">
                Projects high-dimensional Proposal DNA embeddings into clickable
                department clusters to expose saturated topics and open research
                gaps.
              </p>
            </div>
            <span className="rounded-[4px] bg-[#f3f4f6] px-[8px] py-[3px] text-[11px] font-medium text-[#4b5563]">
              D3.js Mount Ready
            </span>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-[10px] sm:grid-cols-2 lg:grid-cols-4">
            {UMAP_CLUSTERS.map((cluster) => (
              <div
                key={cluster.name}
                className="flex items-center gap-[8px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] py-[8px]"
              >
                <span
                  aria-hidden="true"
                  className={`h-[10px] w-[10px] shrink-0 rounded-full ${cluster.color}`}
                />
                <div className="min-w-0 flex-1">
                  <p className="truncate text-[12px] font-medium text-[#111827]">
                    {cluster.name}
                  </p>
                  <p className="text-[11px] text-[#4b5563]">
                    {cluster.count} proposals
                  </p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
