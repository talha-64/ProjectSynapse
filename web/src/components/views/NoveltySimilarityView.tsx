import { useMemo, useState } from "react";
import infoTealIcon from "../../assets/figma/info-teal.svg";
import type { ProposalDetail } from "../../types/proposal";

interface SimilarityMatchFixture {
  id: string;
  title: string;
  session: string;
  semanticScore: number;
  jaccardScore: number;
  astScore: number;
  overlapSummary: string;
}

const MATCH_FIXTURES: SimilarityMatchFixture[] = [
  {
    id: "sim-1",
    title: "FYP-2024-088 · Academic Plagiarism & Topic Graph",
    session: "Fall 2024",
    semanticScore: 0.78,
    jaccardScore: 0.62,
    astScore: 0.44,
    overlapSummary: "Shared pgvector semantic indexing and academic archive scope",
  },
  {
    id: "sim-2",
    title: "FYP-2025-031 · ThesisCheck Semantic Deduplicator",
    session: "Spring 2025",
    semanticScore: 0.64,
    jaccardScore: 0.55,
    astScore: 0.31,
    overlapSummary: "Similar FastAPI + PyMuPDF PDF extraction pipeline",
  },
  {
    id: "sim-3",
    title: "FYP-2023-112 · Department Project Lineage Tracker",
    session: "Fall 2023",
    semanticScore: 0.49,
    jaccardScore: 0.4,
    astScore: 0.22,
    overlapSummary: "Neo4j project-to-domain graph modeling",
  },
];

interface NoveltySimilarityViewProps {
  selectedProposal: ProposalDetail | null;
  defaultThresholdPct?: number;
}

export function NoveltySimilarityView({
  selectedProposal,
  defaultThresholdPct = 15,
}: NoveltySimilarityViewProps) {
  const [thresholdPct, setThresholdPct] = useState(defaultThresholdPct);
  const [semanticWeight, setSemanticWeight] = useState(55);
  const [jaccardWeight, setJaccardWeight] = useState(25);
  const [astWeight, setAstWeight] = useState(20);

  const scoredMatches = useMemo(() => {
    const totalWeight = Math.max(1, semanticWeight + jaccardWeight + astWeight);
    return MATCH_FIXTURES.map((item) => {
      const composite =
        (item.semanticScore * semanticWeight +
          item.jaccardScore * jaccardWeight +
          item.astScore * astWeight) /
        totalWeight;
      return {
        ...item,
        compositePct: Math.round(composite * 100),
      };
    })
      .filter((item) => item.compositePct >= thresholdPct)
      .sort((a, b) => b.compositePct - a.compositePct);
  }, [thresholdPct, semanticWeight, jaccardWeight, astWeight]);

  const subjectTitle =
    selectedProposal?.dna?.title ||
    selectedProposal?.original_filename ||
    "FYP-2026-014 · Project Synapse (Sample Fixture)";

  return (
    <section
      aria-label="Novelty & Similarity"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1040px] flex-col gap-[20px]">
        <div className="flex flex-col gap-[6px]">
          <p className="text-[12px] font-semibold leading-[20px] text-[#0f766e]">
            Multi-Factor Similarity Engine
          </p>
          <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827] lg:text-[28px]">
            Novelty &amp; Similarity
          </h1>
          <p className="text-[13px] text-[#4b5563]">
            Evaluating proposal:{" "}
            <span className="font-medium text-[#111827]">{subjectTitle}</span>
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
              Slice 2 Preview · Pending Backend Wiring:
            </strong>{" "}
            Displaying typed placeholder similarity fixtures. Live pgvector HNSW,
            Jaccard tech-stack, and AST Winnowing endpoints will bind here in
            Feature Slice 2.
          </span>
        </div>

        {/* Multi-factor breakdown summary cards */}
        <div className="grid grid-cols-1 gap-[12px] sm:grid-cols-3">
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              Semantic Vector (pgvector)
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#111827]">
              {semanticWeight}% weight
            </p>
            <p className="mt-0.5 text-[12px] text-[#4b5563]">
              Cosine similarity over Proposal DNA embeddings
            </p>
          </div>
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              Tech Stack Jaccard
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#111827]">
              {jaccardWeight}% weight
            </p>
            <p className="mt-0.5 text-[12px] text-[#4b5563]">
              Normalized library &amp; framework set overlap
            </p>
          </div>
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              Structural AST
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#111827]">
              {astWeight}% weight
            </p>
            <p className="mt-0.5 text-[12px] text-[#4b5563]">
              Winnowing + Rabin-Karp repository fingerprint
            </p>
          </div>
        </div>

        {/* Threshold & Weight Controls */}
        <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[16px]">
          <h2 className="text-[14px] font-semibold text-[#111827]">
            Threshold &amp; Weight Controls
          </h2>
          <div className="mt-3 grid grid-cols-1 gap-[16px] sm:grid-cols-2 lg:grid-cols-4">
            <label className="flex flex-col gap-1 text-[12px] text-[#4b5563]">
              <span className="font-medium text-[#111827]">
                Match Threshold: {thresholdPct}%
              </span>
              <input
                type="range"
                min={0}
                max={95}
                value={thresholdPct}
                onChange={(e) => setThresholdPct(Number(e.target.value))}
                aria-label="Match threshold percentage"
                className="accent-[#0f766e]"
              />
            </label>
            <label className="flex flex-col gap-1 text-[12px] text-[#4b5563]">
              <span className="font-medium text-[#111827]">
                Semantic Weight: {semanticWeight}
              </span>
              <input
                type="range"
                min={0}
                max={100}
                value={semanticWeight}
                onChange={(e) => setSemanticWeight(Number(e.target.value))}
                aria-label="Semantic weight"
                className="accent-[#0f766e]"
              />
            </label>
            <label className="flex flex-col gap-1 text-[12px] text-[#4b5563]">
              <span className="font-medium text-[#111827]">
                Jaccard Weight: {jaccardWeight}
              </span>
              <input
                type="range"
                min={0}
                max={100}
                value={jaccardWeight}
                onChange={(e) => setJaccardWeight(Number(e.target.value))}
                aria-label="Jaccard weight"
                className="accent-[#0f766e]"
              />
            </label>
            <label className="flex flex-col gap-1 text-[12px] text-[#4b5563]">
              <span className="font-medium text-[#111827]">
                AST Weight: {astWeight}
              </span>
              <input
                type="range"
                min={0}
                max={100}
                value={astWeight}
                onChange={(e) => setAstWeight(Number(e.target.value))}
                aria-label="AST weight"
                className="accent-[#0f766e]"
              />
            </label>
          </div>
        </div>

        {/* Matched Proposals Table */}
        <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
          <div className="flex items-center justify-between border-b border-[#e5e7eb] px-[16px] py-[12px]">
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Matched Prior Proposals
            </h2>
            <span className="text-[12px] text-[#4b5563]">
              {scoredMatches.length} matches above {thresholdPct}%
            </span>
          </div>

          {scoredMatches.length === 0 ? (
            <p className="px-[16px] py-[24px] text-center text-[13px] text-[#4b5563]">
              No prior proposals exceed the {thresholdPct}% composite threshold.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-[12px]">
                <thead>
                  <tr className="border-b border-[#e5e7eb] bg-[#fafafa] text-[10px] font-semibold uppercase tracking-[0.08em] text-[#4b5563]">
                    <th className="px-[16px] py-[10px]">Proposal</th>
                    <th className="px-[12px] py-[10px]">Semantic</th>
                    <th className="px-[12px] py-[10px]">Jaccard</th>
                    <th className="px-[12px] py-[10px]">AST</th>
                    <th className="px-[16px] py-[10px] text-right">
                      Composite
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#e5e7eb]">
                  {scoredMatches.map((match) => (
                    <tr key={match.id} className="hover:bg-[#fafafa]">
                      <td className="px-[16px] py-[12px]">
                        <p className="font-semibold text-[#111827]">
                          {match.title}
                        </p>
                        <p className="mt-0.5 text-[11px] text-[#4b5563]">
                          {match.session} · {match.overlapSummary}
                        </p>
                      </td>
                      <td className="px-[12px] py-[12px] text-[#4b5563]">
                        {Math.round(match.semanticScore * 100)}%
                      </td>
                      <td className="px-[12px] py-[12px] text-[#4b5563]">
                        {Math.round(match.jaccardScore * 100)}%
                      </td>
                      <td className="px-[12px] py-[12px] text-[#4b5563]">
                        {Math.round(match.astScore * 100)}%
                      </td>
                      <td className="px-[16px] py-[12px] text-right">
                        <span
                          className={`inline-flex rounded-[4px] px-[8px] py-[2px] text-[11px] font-semibold ${
                            match.compositePct >= 65
                              ? "bg-[#fffbeb] text-[#92400e]"
                              : "bg-[#ecfdf5] text-[#065f46]"
                          }`}
                        >
                          {match.compositePct}%
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
