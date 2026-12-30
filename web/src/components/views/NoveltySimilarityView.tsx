import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowUpRight,
  CheckCircle2,
  GitBranch,
  Lock,
  RefreshCw,
  SlidersHorizontal,
  X,
} from "lucide-react";
import {
  fetchProposalSimilarity,
  runProposalSimilarity,
  updateMatchVerdict,
  type SimilarityAssessment,
  type SimilarityMatchItem,
  type SimilarityReport,
} from "../../api/similarity";
import { ApiError } from "../../api/client";
import { useAuth } from "../../context/AuthContext";
import type { WorkspaceRouteId } from "../../types/navigation";
import type { ProposalDetail, ProposalSummary } from "../../types/proposal";
import { CalibrationPanel } from "../CalibrationPanel";

interface NoveltySimilarityViewProps {
  selectedProposal: ProposalDetail | null;
  proposals?: ProposalSummary[];
  defaultThresholdPct?: number;
  onSelectProposal?: (proposalId: string) => void;
  onOpenProposalDna?: (proposalId: string) => void;
  onNavigate?: (route: WorkspaceRouteId) => void;
}

type MatchFilterTab = "all" | "high_overlap" | "lineage";

function assessmentBadge(assessment: SimilarityAssessment): {
  label: string;
  className: string;
} {
  switch (assessment) {
    case "evolved_lineage":
      return {
        label: "Evolved Lineage",
        className: "border border-[#99f6e4] bg-[#f0fdfa] text-[#0f766e]",
      };
    case "duplicate_overlap":
      return {
        label: "Duplicate Overlap",
        className: "border border-[#fecaca] bg-[#fef2f2] text-[#991b1b]",
      };
    case "overlap_flag":
      return {
        label: "Overlap Flag",
        className: "border border-[#fde68a] bg-[#fffbeb] text-[#92400e]",
      };
    default:
      return {
        label: "Distinct",
        className: "border border-[#e5e7eb] bg-[#f3f4f6] text-[#4b5563]",
      };
  }
}

function HighlightedExcerpt({
  text,
  phrases,
}: {
  text: string;
  phrases: string[];
}) {
  if (!text) {
    return (
      <span className="italic text-[#6b7280]">No excerpt extracted.</span>
    );
  }
  const cleanPhrases = phrases
    .filter((p) => p && p.trim().length >= 3)
    .sort((a, b) => b.length - a.length);
  if (cleanPhrases.length === 0) {
    return <>{text}</>;
  }

  const escaped = cleanPhrases.map((p) =>
    p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")
  );
  const regex = new RegExp(`(${escaped.join("|")})`, "gi");
  const parts = text.split(regex);

  return (
    <>
      {parts.map((part, idx) => {
        const isMatch = cleanPhrases.some(
          (p) => p.toLowerCase() === part.toLowerCase()
        );
        if (isMatch) {
          return (
            <mark
              key={idx}
              className="rounded-[3px] bg-[#f0fdfa] px-[3px] py-[1px] font-medium text-[#0f766e]"
            >
              {part}
            </mark>
          );
        }
        return <span key={idx}>{part}</span>;
      })}
    </>
  );
}

interface FactorDisplayItem {
  key:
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
  label: string;
  cluster: "Idea & Scope" | "Design & Build" | "Lineage";
  score: number | null;
}

function buildFactorDisplayItems(
  match: SimilarityMatchItem
): FactorDisplayItem[] {
  const fs = match.factor_scores;
  return [
    {
      key: "semantic",
      label: "Semantic DNA",
      cluster: "Idea & Scope",
      score: fs?.semantic ?? match.semantic_score,
    },
    {
      key: "problem_statement",
      label: "Problem Statement",
      cluster: "Idea & Scope",
      score: fs !== undefined ? fs.problem_statement : match.problem_score,
    },
    {
      key: "proposed_solution",
      label: "Proposed Solution",
      cluster: "Idea & Scope",
      score: fs !== undefined ? fs.proposed_solution : match.problem_score,
    },
    {
      key: "objectives",
      label: "Objectives",
      cluster: "Idea & Scope",
      score: fs?.objectives ?? null,
    },
    {
      key: "research_questions",
      label: "Research Questions",
      cluster: "Idea & Scope",
      score: fs?.research_questions ?? null,
    },
    {
      key: "key_features",
      label: "Key Features",
      cluster: "Design & Build",
      score: fs?.key_features ?? null,
    },
    {
      key: "architecture",
      label: "Architecture",
      cluster: "Design & Build",
      score: fs !== undefined ? fs.architecture : match.architecture_score,
    },
    {
      key: "tech_stack",
      label: "Tech Stack",
      cluster: "Design & Build",
      score: fs !== undefined ? fs.tech_stack : match.tech_stack_score,
    },
    {
      key: "datasets_inputs",
      label: "Datasets & Inputs",
      cluster: "Design & Build",
      score: fs?.datasets_inputs ?? null,
    },
    {
      key: "graph_lineage",
      label: "Graph Lineage",
      cluster: "Lineage",
      score:
        fs !== undefined
          ? fs.graph_lineage
          : match.graph_lineage_score > 0
            ? match.graph_lineage_score
            : null,
    },
  ];
}

function buildPlainEnglishSummary(
  report: SimilarityReport,
  match: SimilarityMatchItem,
  factors: FactorDisplayItem[],
  minThresholdPct: number
): {
  takeaway: string;
  overlaps: string[];
  differs: string[];
  isSemanticRetained: boolean;
} {
  const compositePct = Number((match.composite_score * 100).toFixed(1));
  const distinctPct = Number(Math.max(0, 100 - compositePct).toFixed(1));
  const semanticPct = Math.round(match.semantic_score * 100);
  const isSemanticRetained = compositePct < minThresholdPct;

  const scored = factors.filter(
    (f): f is FactorDisplayItem & { score: number } => f.score !== null
  );
  const rankedDesc = [...scored].sort((a, b) => b.score - a.score);
  const rankedAsc = [...scored].sort((a, b) => a.score - b.score);

  const topTwo = rankedDesc.filter((f) => f.score > 0).slice(0, 2);
  let takeaway: string;
  if (isSemanticRetained) {
    takeaway = `${compositePct.toFixed(1)}% composite overlap (${distinctPct.toFixed(1)}% distinct) — surfaced because semantic alignment (${semanticPct}%) meets the ${minThresholdPct}% threshold.`;
  } else if (topTwo.length >= 2) {
    takeaway = `${compositePct.toFixed(1)}% composite overlap (${distinctPct.toFixed(1)}% distinct) — strongest alignment in ${topTwo[0].label} (${Math.round(topTwo[0].score * 100)}%) and ${topTwo[1].label} (${Math.round(topTwo[1].score * 100)}%).`;
  } else if (topTwo.length === 1) {
    takeaway = `${compositePct.toFixed(1)}% composite overlap (${distinctPct.toFixed(1)}% distinct) — primarily aligned in ${topTwo[0].label} (${Math.round(topTwo[0].score * 100)}%).`;
  } else {
    takeaway = `${compositePct.toFixed(1)}% composite overlap (${distinctPct.toFixed(1)}% distinct) with minimal section-level alignment.`;
  }

  const overlaps: string[] = [];
  const strongFactors = rankedDesc.filter((f) => f.score >= 0.2).slice(0, 2);
  if (strongFactors.length > 0) {
    overlaps.push(
      `Highest section overlap: ${strongFactors
        .map((f) => `${f.label} (${Math.round(f.score * 100)}%)`)
        .join(", ")}.`
    );
  } else if (topTwo.length > 0) {
    overlaps.push(
      `Moderate signal in ${topTwo
        .map((f) => `${f.label} (${Math.round(f.score * 100)}%)`)
        .join(", ")}.`
    );
  }

  const sharedTools = match.snippets.shared_tools ?? [];
  const sharedConcepts = match.snippets.shared_concepts ?? [];
  if (sharedTools.length > 0) {
    overlaps.push(`Shared tools: ${sharedTools.slice(0, 4).join(", ")}.`);
  }
  if (sharedConcepts.length > 0) {
    overlaps.push(
      `Shared domain concepts: ${sharedConcepts.slice(0, 4).join(", ")}.`
    );
  } else if (match.snippets.shared_phrases.length > 0 && overlaps.length < 2) {
    overlaps.push(
      `Recurring phrases: ${match.snippets.shared_phrases
        .slice(0, 3)
        .join(", ")}.`
    );
  }
  if (overlaps.length === 0) {
    overlaps.push("Low lexical overlap; retained for manual review.");
  }

  const differs: string[] = [];
  const lowFactors = rankedAsc.filter((f) => f.score < 0.2).slice(0, 2);
  if (lowFactors.length > 0) {
    differs.push(
      `Distinct framing in ${lowFactors
        .map((f) => `${f.label} (${Math.round(f.score * 100)}%)`)
        .join(", ")}.`
    );
  }
  if (
    report.proposal_domain &&
    match.target_domain &&
    report.proposal_domain.toLowerCase() !== match.target_domain.toLowerCase()
  ) {
    differs.push(
      `Different domain focus (${report.proposal_domain} vs. ${match.target_domain}).`
    );
  }
  const missingSections = factors.filter(
    (f) => f.key !== "graph_lineage" && f.score === null
  );
  if (missingSections.length > 0) {
    differs.push(
      `Not compared (${missingSections.map((f) => f.label).join(", ")} absent in one proposal).`
    );
  }
  if (differs.length === 0) {
    differs.push("Closely aligned across all extracted sections.");
  }

  return { takeaway, overlaps, differs, isSemanticRetained };
}

export function NoveltySimilarityView({
  selectedProposal,
  proposals = [],
  defaultThresholdPct = 15,
  onSelectProposal,
  onOpenProposalDna,
  onNavigate,
}: NoveltySimilarityViewProps) {
  const { activeWorkspace } = useAuth();
  const role = activeWorkspace?.role ?? "student_submitter";
  const isStudent = role === "student_submitter";
  const canInspectOverlap = !isStudent;
  const isEvaluatorOrAdmin =
    role === "faculty_evaluator" || role === "tenant_admin";
  const isAdmin = role === "tenant_admin";

  const [overlapOverrideId, setOverlapOverrideId] = useState<string | null>(null);
  const [previousStack, setPreviousStack] = useState<
    Array<{ id: string; title: string }>
  >([]);

  const baseProposalId = selectedProposal?.id ?? proposals[0]?.id ?? null;
  const activeProposalId = overlapOverrideId ?? baseProposalId;
  const proposalsFingerprint = useMemo(
    () => proposals.map((p) => `${p.id}:${p.updated_at}`).join("|"),
    [proposals]
  );

  const [report, setReport] = useState<SimilarityReport | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [filterTab, setFilterTab] = useState<MatchFilterTab>("all");
  const [domainFilter, setDomainFilter] = useState<string>("all");
  const [selectedMatchId, setSelectedMatchId] = useState<string | null>(null);

  const [verdictNote, setVerdictNote] = useState("");
  const [isSavingVerdict, setIsSavingVerdict] = useState(false);
  const [verdictBanner, setVerdictBanner] = useState<string | null>(null);
  const [showCalibrationDrawer, setShowCalibrationDrawer] = useState(false);

  const loadReport = useCallback(async (proposalId: string) => {
    setIsLoading(true);
    setError(null);
    setVerdictBanner(null);
    try {
      const data = await fetchProposalSimilarity(proposalId, true);
      setReport(data);
      setSelectedMatchId((prev) =>
        data.matches.some((m) => m.id === prev)
          ? prev
          : data.matches[0]?.id ?? null
      );
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to load similarity report."
      );
      setReport(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    setReport(null);
    setSelectedMatchId(null);
    setError(null);
    setVerdictBanner(null);
  }, [activeWorkspace?.id]);

  useEffect(() => {
    if (activeProposalId) {
      void loadReport(activeProposalId);
    } else {
      setReport(null);
      setSelectedMatchId(null);
    }
  }, [activeProposalId, activeWorkspace?.id, proposalsFingerprint, loadReport]);

  const handleRunSimilarity = async () => {
    if (!activeProposalId) return;
    setIsRunning(true);
    setError(null);
    setVerdictBanner(null);
    try {
      const data = await runProposalSimilarity(activeProposalId);
      setReport(data);
      setSelectedMatchId(data.matches[0]?.id ?? null);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to recompute similarity."
      );
    } finally {
      setIsRunning(false);
    }
  };

  const domains = useMemo(() => {
    const set = new Set<string>();
    (report?.matches ?? []).forEach((m) => {
      if (m.target_domain) set.add(m.target_domain);
    });
    return Array.from(set).sort();
  }, [report]);

  const filteredMatches = useMemo(() => {
    const base = report?.matches ?? [];
    return base.filter((m) => {
      if (domainFilter !== "all" && m.target_domain !== domainFilter) {
        return false;
      }
      if (filterTab === "high_overlap") {
        return (
          m.assessment === "overlap_flag" ||
          m.assessment === "duplicate_overlap" ||
          m.composite_score >= 0.45
        );
      }
      if (filterTab === "lineage") {
        return m.assessment === "evolved_lineage";
      }
      return true;
    });
  }, [report, filterTab, domainFilter]);

  const selectedMatch: SimilarityMatchItem | null = useMemo(() => {
    if (filteredMatches.length === 0) return null;
    return (
      filteredMatches.find((m) => m.id === selectedMatchId) ??
      filteredMatches[0]
    );
  }, [filteredMatches, selectedMatchId]);

  useEffect(() => {
    setVerdictNote(selectedMatch?.verdict_note ?? "");
  }, [selectedMatch?.id, selectedMatch?.verdict_note]);

  const handleVerdict = async (
    assessment: "evolved_lineage" | "duplicate_overlap" | "distinct"
  ) => {
    if (!selectedMatch || !isEvaluatorOrAdmin) return;
    setIsSavingVerdict(true);
    setError(null);
    setVerdictBanner(null);
    try {
      const updated = await updateMatchVerdict(selectedMatch.id, {
        assessment,
        verdict_note: verdictNote.trim() || undefined,
      });
      setReport((prev) =>
        prev
          ? {
              ...prev,
              matches: prev.matches.map((m) =>
                m.id === updated.id ? updated : m
              ),
            }
          : prev
      );
      setVerdictBanner(
        `Saved verdict "${assessmentBadge(updated.assessment).label}" for ${updated.target_title}.`
      );
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to save evaluator verdict."
      );
    } finally {
      setIsSavingVerdict(false);
    }
  };

  const minThresholdPct =
    report?.min_similarity_score_pct ??
    activeWorkspace?.min_similarity_score_pct ??
    defaultThresholdPct;

  const clearedForPitch = (report?.overall_novelty_score ?? 100) >= 65;

  const sharedAttribution = useMemo(() => {
    if (!report) return null;
    const parts = [
      report.uploaded_by_name ? `Uploaded by ${report.uploaded_by_name}` : null,
      report.team_name ?? null,
      report.supervisor_name
        ? `Supervisor: ${report.supervisor_name}`
        : report.team_name
          ? "Supervisor: Not assigned"
          : null,
    ].filter(Boolean);
    return parts.length > 0 ? parts.join(" · ") : null;
  }, [report]);

  const reportUpdatedLabel = useMemo(() => {
    const raw = report?.updated_at ?? report?.created_at;
    if (!raw) return null;
    const parsed = new Date(raw);
    if (Number.isNaN(parsed.getTime())) return null;
    return parsed.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }, [report?.updated_at, report?.created_at]);

  return (
    <section
      aria-label="Novelty & Similarity"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-[#fafafa] px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1180px] flex-col gap-[20px]">
        {/* Header Bar */}
        {previousStack.length > 0 && (
          <div
            data-testid="overlap-back-breadcrumb"
            className="flex flex-wrap items-center justify-between gap-[8px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[8px] text-[12px] text-[#0f766e]"
          >
            <button
              type="button"
              onClick={() => {
                const prev = previousStack[previousStack.length - 1];
                setPreviousStack((stack) => stack.slice(0, -1));
                setOverlapOverrideId(
                  previousStack.length === 1 ? null : prev.id
                );
              }}
              className="inline-flex items-center gap-[6px] font-semibold text-[#0f766e] hover:underline"
            >
              <ArrowLeft
                aria-hidden="true"
                strokeWidth={1.5}
                className="h-[14px] w-[14px]"
              />
              <span>
                Back to {previousStack[previousStack.length - 1].title}
              </span>
            </button>
            <span className="text-[11px]">
              Viewing overlapping workspace proposal
            </span>
          </div>
        )}

        <div className="flex flex-col gap-[12px] sm:flex-row sm:items-end sm:justify-between">
          <div>
            <p className="text-[12px] font-semibold leading-[18px] text-[#0f766e]">
              {isStudent
                ? "Proposal Novelty Self-Check"
                : "pgvector HNSW · Multi-Factor Similarity Engine"}
            </p>
            <h1 className="mt-[2px] text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827] lg:text-[28px]">
              {isStudent ? "Novelty self-check" : "Novelty & Similarity"}
            </h1>
            <p className="mt-[2px] text-[13px] text-[#4b5563]">
              {isStudent
                ? "Review the latest novelty and archive overlap results for your team's proposal."
                : "Compare proposals against the tenant archive using calibrated multi-factor embeddings."}
            </p>
            {sharedAttribution && (
              <p
                data-testid="similarity-shared-attribution"
                className="mt-[4px] text-[12px] font-medium text-[#111827]"
              >
                {sharedAttribution}
              </p>
            )}
            {report && (report.auto_refreshed || reportUpdatedLabel) && (
              <div
                data-testid="similarity-freshness-bar"
                className="mt-[6px] flex flex-wrap items-center gap-[8px] text-[11px] text-[#4b5563]"
              >
                {report.auto_refreshed && (
                  <span className="rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[6px] py-[1px] font-medium text-[#0f766e]">
                    Auto-updated after new submission
                  </span>
                )}
                {reportUpdatedLabel && (
                  <span className="tabular-nums">
                    Updated {reportUpdatedLabel}
                  </span>
                )}
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-[8px]">
            {proposals.length > 0 && (
              <select
                aria-label="Select proposal for similarity"
                value={activeProposalId ?? ""}
                onChange={(e) => onSelectProposal?.(e.target.value)}
                className="h-[34px] max-w-[260px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#111827] focus:border-[#2563eb] focus:outline-none"
              >
                {proposals.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.title || p.original_filename}
                  </option>
                ))}
              </select>
            )}

            {activeProposalId && (
              <button
                type="button"
                onClick={() => void handleRunSimilarity()}
                disabled={isRunning || isLoading}
                className="inline-flex h-[34px] items-center gap-[6px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#111827] transition hover:bg-[#f3f4f6] disabled:opacity-50"
              >
                <RefreshCw
                  aria-hidden="true"
                  strokeWidth={1.5}
                  className={`h-[13px] w-[13px] ${
                    isRunning ? "animate-spin" : ""
                  }`}
                />
                <span>{isRunning ? "Running..." : "Re-run Analysis"}</span>
              </button>
            )}

            {isEvaluatorOrAdmin && (
              <button
                type="button"
                onClick={() => setShowCalibrationDrawer((v) => !v)}
                className="inline-flex h-[34px] items-center gap-[6px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#111827] transition hover:bg-[#f3f4f6]"
              >
                <SlidersHorizontal
                  aria-hidden="true"
                  strokeWidth={1.5}
                  className="h-[13px] w-[13px]"
                />
                <span>Calibrate Weights</span>
              </button>
            )}

            {isAdmin && (
              <button
                type="button"
                onClick={() => onNavigate?.("settings")}
                className="inline-flex h-[34px] items-center rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#2563eb] transition hover:bg-[#eff6ff]"
              >
                Edit Tenant Threshold
              </button>
            )}
          </div>
        </div>

        {/* Optional Evaluator/Admin Calibration Drawer */}
        {isEvaluatorOrAdmin && showCalibrationDrawer && (
          <div className="relative">
            <div className="mb-[8px] flex items-center justify-between">
              <span className="text-[12px] font-semibold text-[#111827]">
                Workspace Similarity Calibration Drawer
              </span>
              <button
                type="button"
                aria-label="Close calibration drawer"
                onClick={() => setShowCalibrationDrawer(false)}
                className="inline-flex h-[28px] w-[28px] items-center justify-center rounded-[6px] border border-[#e5e7eb] bg-white text-[#4b5563] hover:text-[#111827]"
              >
                <X strokeWidth={1.5} className="h-[14px] w-[14px]" />
              </button>
            </div>
            <CalibrationPanel
              canEdit={isEvaluatorOrAdmin}
              onApplied={() => {
                if (activeProposalId) {
                  void loadReport(activeProposalId);
                }
              }}
            />
          </div>
        )}

        {error && (
          <div
            role="alert"
            className="flex items-start gap-[8px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[12px] py-[10px] text-[12px] text-[#991b1b]"
          >
            <AlertTriangle
              aria-hidden="true"
              strokeWidth={1.5}
              className="mt-[1px] h-[14px] w-[14px] shrink-0"
            />
            <span>{error}</span>
          </div>
        )}

        {verdictBanner && (
          <div className="rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[10px] text-[12px] text-[#0f766e]">
            {verdictBanner}
          </div>
        )}

        {/* Empty / Loading / Pending States */}
        {!activeProposalId ? (
          <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[24px] text-center">
            <p className="text-[14px] font-semibold text-[#111827]">
              No proposal selected
            </p>
            <p className="mt-[4px] text-[12px] text-[#4b5563]">
              Upload or select an extracted proposal in the Proposals view to
              inspect its multi-factor novelty score.
            </p>
          </div>
        ) : isLoading && !report ? (
          <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[24px] text-center text-[13px] text-[#4b5563]">
            Computing pgvector HNSW similarity against tenant archive...
          </div>
        ) : report?.status === "pending" ? (
          <div className="flex flex-col items-center gap-[10px] rounded-[8px] border border-[#e5e7eb] bg-white p-[28px] text-center">
            <span className="rounded-[4px] border border-[#fde68a] bg-[#fffbeb] px-[8px] py-[2px] text-[11px] font-semibold text-[#92400e]">
              Pending similarity run
            </span>
            <p className="text-[14px] font-semibold text-[#111827]">
              {report.proposal_title}
            </p>
            <p className="max-w-[460px] text-[12px] text-[#4b5563]">
              Similarity scoring has not completed yet for this proposal. Run
              analysis now to generate section embeddings and compare against
              the workspace archive.
            </p>
            <button
              type="button"
              onClick={() => void handleRunSimilarity()}
              disabled={isRunning}
              className="mt-[4px] inline-flex h-[36px] items-center gap-[6px] rounded-[6px] bg-[#2563eb] px-[14px] text-[12px] font-semibold text-white transition hover:bg-[#1d4ed8] disabled:opacity-50"
            >
              <RefreshCw
                aria-hidden="true"
                strokeWidth={1.5}
                className={`h-[14px] w-[14px] ${
                  isRunning ? "animate-spin" : ""
                }`}
              />
              <span>
                {isRunning ? "Running..." : "Run Similarity Analysis"}
              </span>
            </button>
          </div>
        ) : report ? (
          <>
            {/* KPI Summary Row */}
            {isStudent ? (
              <div className="rounded-[8px] border border-[#e5e7eb] bg-white">
                <div className="flex flex-wrap items-center justify-between gap-[12px] border-b border-[#e5e7eb] px-[20px] py-[16px]">
                  <div>
                    <p className="text-[16px] font-semibold text-[#111827]">
                      {report.proposal_title}
                    </p>
                    <p className="text-[12px] text-[#4b5563]">
                      {[
                        report.proposal_domain,
                        report.uploaded_by_name
                          ? `Uploaded by ${report.uploaded_by_name}`
                          : null,
                        report.team_name,
                        `Calibration v${report.calibration_version}`,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </p>
                  </div>
                  <div className="flex items-center gap-[8px]">
                    <span className="text-[12px] font-medium text-[#4b5563]">
                      Self-check status
                    </span>
                    <span
                      className={`inline-flex items-center gap-[5px] rounded-full px-[10px] py-[3px] text-[12px] font-medium ${
                        clearedForPitch
                          ? "bg-[#f0fdfa] text-[#0f766e]"
                          : "bg-[#fffbeb] text-[#92400e]"
                      }`}
                    >
                      <CheckCircle2
                        aria-hidden="true"
                        strokeWidth={1.5}
                        className="h-[13px] w-[13px]"
                      />
                      {clearedForPitch
                        ? "Cleared for Pitch"
                        : "Overlap Review Needed"}
                    </span>
                  </div>
                </div>
                <div className="grid grid-cols-1 divide-y divide-[#e5e7eb] sm:grid-cols-3 sm:divide-x sm:divide-y-0">
                  <div className="px-[20px] py-[16px]">
                    <p className="text-[12px] font-medium text-[#4b5563]">
                      Overall Novelty
                    </p>
                    <p className="mt-[4px] text-[28px] font-semibold tabular-nums leading-[34px] text-[#111827]">
                      {report.overall_novelty_score.toFixed(1)}%
                    </p>
                    <p className="mt-[2px] text-[12px] text-[#4b5563]">
                      Composite novelty result
                    </p>
                  </div>
                  <div className="px-[20px] py-[16px]">
                    <p className="text-[12px] font-medium text-[#4b5563]">
                      Max Archive Overlap
                    </p>
                    <p className="mt-[4px] text-[28px] font-semibold tabular-nums leading-[34px] text-[#111827]">
                      {report.max_archive_overlap.toFixed(1)}%
                    </p>
                    <p className="mt-[2px] text-[12px] text-[#4b5563]">
                      Highest overlap with prior work
                    </p>
                  </div>
                  <div className="px-[20px] py-[16px]">
                    <p className="text-[12px] font-medium text-[#4b5563]">
                      Vector Score
                    </p>
                    <p className="mt-[4px] text-[28px] font-semibold tabular-nums leading-[34px] text-[#111827]">
                      {report.max_semantic_score.toFixed(2)}
                    </p>
                    <p className="mt-[2px] text-[12px] text-[#4b5563]">
                      Semantic cosine similarity
                    </p>
                  </div>
                </div>
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-[12px] sm:grid-cols-2 lg:grid-cols-4">
                <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[16px]">
                  <p className="text-[12px] font-medium text-[#4b5563]">
                    Overall Novelty Score
                  </p>
                  <p className="mt-[4px] text-[26px] font-semibold tabular-nums text-[#111827]">
                    {report.overall_novelty_score.toFixed(1)}%
                  </p>
                  <p className="mt-[4px] text-[11px] font-medium text-[#0f766e]">
                    {clearedForPitch
                      ? "High Novelty · Cleared for Pitch"
                      : "Overlap Review Required"}
                  </p>
                </div>
                <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[16px]">
                  <p className="text-[12px] font-medium text-[#4b5563]">
                    Highest Archive Overlap
                  </p>
                  <p className="mt-[4px] text-[26px] font-semibold tabular-nums text-[#111827]">
                    {report.max_archive_overlap.toFixed(1)}%
                  </p>
                  <p className="mt-[4px] truncate text-[11px] text-[#4b5563]">
                    {report.matches[0]
                      ? `${report.matches[0].target_title} · ${report.matches[0].target_cohort}`
                      : "No archive matches above threshold"}
                  </p>
                </div>
                <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[16px]">
                  <p className="text-[12px] font-medium text-[#4b5563]">
                    Semantic Vector Score
                  </p>
                  <p className="mt-[4px] text-[26px] font-semibold tabular-nums text-[#111827]">
                    {report.max_semantic_score.toFixed(2)}
                  </p>
                  <p className="mt-[4px] text-[11px] text-[#4b5563]">
                    Archive cosine similarity (pgvector)
                  </p>
                </div>
                <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[16px]">
                  <p className="text-[12px] font-medium text-[#4b5563]">
                    Architecture / Stack Overlap
                  </p>
                  <p className="mt-[4px] text-[26px] font-semibold tabular-nums text-[#111827]">
                    {report.max_arch_stack_overlap.toFixed(1)}%
                  </p>
                  <p className="mt-[4px] text-[11px] text-[#4b5563]">
                    Architecture and technology
                  </p>
                </div>
              </div>
            )}

            {/* Filter Bar */}
            <div className="flex flex-wrap items-center justify-between gap-[10px]">
              <div className="flex flex-wrap items-center gap-[6px]">
                {(
                  [
                    {
                      id: "all",
                      label: `All Matches (${report.matches.length})`,
                    },
                    { id: "high_overlap", label: "High Overlap" },
                    { id: "lineage", label: "Lineage Candidates" },
                  ] as const
                ).map((tab) => (
                  <button
                    key={tab.id}
                    type="button"
                    onClick={() => setFilterTab(tab.id)}
                    className={`h-[30px] rounded-[6px] px-[10px] text-[12px] font-medium transition ${
                      filterTab === tab.id
                        ? "bg-[#111827] text-white"
                        : "border border-[#e5e7eb] bg-white text-[#4b5563] hover:text-[#111827]"
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              <div className="flex flex-wrap items-center gap-[8px]">
                {domains.length > 0 && (
                  <select
                    aria-label="Filter matches by domain"
                    value={domainFilter}
                    onChange={(e) => setDomainFilter(e.target.value)}
                    className="h-[30px] rounded-[6px] border border-[#e5e7eb] bg-white px-[8px] text-[12px] text-[#111827]"
                  >
                    <option value="all">All Domains</option>
                    {domains.map((d) => (
                      <option key={d} value={d}>
                        {d}
                      </option>
                    ))}
                  </select>
                )}
                <span
                  title={
                    report.matches.some(
                      (m) => m.composite_score * 100 < minThresholdPct
                    )
                      ? `Composite threshold is ${minThresholdPct}%. Matches below ${minThresholdPct}% composite are still shown when Semantic DNA similarity is at least ${minThresholdPct}%.`
                      : `Workspace minimum similarity threshold is ${minThresholdPct}%.`
                  }
                  className="inline-flex h-[30px] items-center rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium tabular-nums text-[#4b5563]"
                >
                  {report.matches.some(
                    (m) => m.composite_score * 100 < minThresholdPct
                  )
                    ? `Min Score: ${minThresholdPct}% · Semantic ≥ ${minThresholdPct}% retained`
                    : `Min Score: ${minThresholdPct}%`}
                </span>
              </div>
            </div>

            {/* Ranked Archive Matches + Selected Match Inspector */}
            <div className="grid grid-cols-1 gap-[16px] lg:grid-cols-12">
              {/* Left: Ranked Table */}
              <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white lg:col-span-7">
                <div className="flex items-center justify-between border-b border-[#e5e7eb] px-[16px] py-[12px]">
                  <div>
                    <h2 className="text-[14px] font-semibold text-[#111827]">
                      Archive matches
                    </h2>
                    <p className="text-[11px] text-[#4b5563]">
                      Ranked by composite score · Calibration v
                      {report.calibration_version}
                    </p>
                  </div>
                  <span className="text-[11px] tabular-nums text-[#4b5563]">
                    Showing {filteredMatches.length} of {report.matches.length}
                  </span>
                </div>

                {filteredMatches.length === 0 ? (
                  <p className="px-[16px] py-[28px] text-center text-[13px] text-[#4b5563]">
                    No archive proposals exceed the {minThresholdPct}% composite
                    threshold for this filter.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse text-left text-[12px]">
                      <thead>
                        <tr className="border-b border-[#e5e7eb] bg-[#fafafa] text-[10px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
                          <th className="px-[14px] py-[10px]">
                            Proposal title
                          </th>
                          <th className="px-[10px] py-[10px]">Cohort</th>
                          <th className="px-[10px] py-[10px]">Composite</th>
                          <th className="px-[10px] py-[10px]">Semantic</th>
                          <th className="px-[10px] py-[10px]">Arch.</th>
                          <th className="px-[14px] py-[10px] text-right">
                            Assessment
                          </th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#e5e7eb]">
                        {filteredMatches.map((match) => {
                          const badge = assessmentBadge(match.assessment);
                          const isSelected = selectedMatch?.id === match.id;
                          return (
                            <tr
                              key={match.id}
                              onClick={() => setSelectedMatchId(match.id)}
                              className={`cursor-pointer transition ${
                                isSelected
                                  ? "bg-[#f0fdfa]/60"
                                  : "hover:bg-[#fafafa]"
                              }`}
                            >
                              <td className="px-[14px] py-[11px]">
                                <p className="font-semibold text-[#111827]">
                                  {match.target_title}
                                </p>
                                <p className="text-[11px] text-[#4b5563]">
                                  {match.target_code} · {match.target_domain}
                                </p>
                              </td>
                              <td className="px-[10px] py-[11px] tabular-nums text-[#4b5563]">
                                {match.target_cohort}
                              </td>
                              <td className="px-[10px] py-[11px] font-semibold tabular-nums text-[#111827]">
                                <span>
                                  {(match.composite_score * 100).toFixed(1)}%
                                </span>
                                {match.composite_score * 100 <
                                  minThresholdPct && (
                                  <span className="mt-[2px] block text-[10px] font-medium text-[#0f766e]">
                                    Semantic-retained
                                  </span>
                                )}
                              </td>
                              <td className="px-[10px] py-[11px] tabular-nums text-[#4b5563]">
                                {match.semantic_score.toFixed(2)}
                              </td>
                              <td className="px-[10px] py-[11px] tabular-nums text-[#4b5563]">
                                {Math.round(match.architecture_score * 100)}%
                              </td>
                              <td className="px-[14px] py-[11px] text-right">
                                <span
                                  className={`inline-flex rounded-[4px] px-[7px] py-[2px] text-[11px] font-medium ${badge.className}`}
                                >
                                  {badge.label}
                                </span>
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}
              </div>

              {/* Right: Selected Archive Match Inspector */}
              <div className="flex flex-col rounded-[8px] border border-[#e5e7eb] bg-white lg:col-span-5">
                {selectedMatch ? (
                  (() => {
                    const factorItems = buildFactorDisplayItems(selectedMatch);
                    const summary = buildPlainEnglishSummary(
                      report,
                      selectedMatch,
                      factorItems,
                      minThresholdPct
                    );
                    const badge = assessmentBadge(selectedMatch.assessment);
                    const clusters: Array<
                      "Idea & Scope" | "Design & Build" | "Lineage"
                    > = ["Idea & Scope", "Design & Build", "Lineage"];
                    const sharedConcepts =
                      selectedMatch.snippets.shared_concepts ?? [];
                    const sharedTools =
                      selectedMatch.snippets.shared_tools ?? [];
                    const sharedDatasets =
                      selectedMatch.snippets.shared_datasets ?? [];
                    const sharedPhrases =
                      selectedMatch.snippets.shared_phrases ?? [];
                    const hasAnyTags =
                      sharedConcepts.length > 0 ||
                      sharedTools.length > 0 ||
                      sharedDatasets.length > 0 ||
                      sharedPhrases.length > 0;

                    return (
                      <>
                        {/* Inspector Header Pairing */}
                        <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
                          <div className="flex flex-wrap items-center justify-between gap-[6px]">
                            <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-[#4b5563]">
                              Selected archive match
                            </p>
                            <div className="flex items-center gap-[6px]">
                              {summary.isSemanticRetained && (
                                <span className="inline-flex rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[6px] py-[1px] text-[10px] font-medium text-[#0f766e]">
                                  Semantic-retained (&lt;{minThresholdPct}%)
                                </span>
                              )}
                              <span
                                className={`inline-flex rounded-[4px] px-[7px] py-[2px] text-[11px] font-medium ${badge.className}`}
                              >
                                {badge.label}
                              </span>
                            </div>
                          </div>
                          <div className="flex flex-wrap items-center justify-between gap-[8px]">
                            <h3 className="mt-[4px] text-[14px] font-semibold text-[#111827]">
                              {selectedMatch.target_code} ·{" "}
                              {selectedMatch.target_title}
                            </h3>
                            {canInspectOverlap && (
                              <div className="mt-[4px] flex items-center gap-[6px]">
                                <button
                                  type="button"
                                  onClick={() => {
                                    setPreviousStack((stack) => [
                                      ...stack,
                                      {
                                        id: report.proposal_id,
                                        title: report.proposal_title,
                                      },
                                    ]);
                                    setOverlapOverrideId(
                                      selectedMatch.target_proposal_id
                                    );
                                  }}
                                  className="inline-flex h-[26px] items-center gap-[4px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[8px] text-[11px] font-semibold text-[#0f766e] transition hover:bg-[#ccfbf1]"
                                >
                                  <span>Inspect Overlap</span>
                                  <ArrowUpRight
                                    aria-hidden="true"
                                    strokeWidth={1.5}
                                    className="h-[12px] w-[12px]"
                                  />
                                </button>
                                {onOpenProposalDna && (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      onOpenProposalDna(
                                        selectedMatch.target_proposal_id
                                      )
                                    }
                                    className="inline-flex h-[26px] items-center gap-[4px] rounded-[6px] border border-[#e5e7eb] bg-white px-[8px] text-[11px] font-medium text-[#111827] transition hover:bg-[#fafafa]"
                                  >
                                    <span>Open DNA</span>
                                  </button>
                                )}
                              </div>
                            )}
                          </div>
                          <p className="mt-[2px] text-[11px] text-[#4b5563]">
                            Comparing {report.proposal_title} vs.{" "}
                            {selectedMatch.target_title} (
                            {selectedMatch.target_cohort})
                          </p>
                          {selectedMatch.decided_by_name && (
                            <p className="mt-[4px] text-[11px] text-[#0f766e]">
                              Verdict recorded by{" "}
                              {selectedMatch.decided_by_name}
                            </p>
                          )}
                        </div>

                        {/* Plain-English Overlap Summary */}
                        <div
                          data-testid="match-plain-summary"
                          className="border-b border-[#e5e7eb] bg-[#fafafa] px-[16px] py-[12px]"
                        >
                          <p className="text-[12px] font-medium leading-[18px] tabular-nums text-[#111827]">
                            {summary.takeaway}
                          </p>
                          <div className="mt-[10px] grid grid-cols-1 gap-[10px] border-t border-[#e5e7eb] pt-[10px] sm:grid-cols-2">
                            <div>
                              <p className="text-[10px] font-semibold uppercase tracking-[0.06em] text-[#0f766e]">
                                What overlaps
                              </p>
                              <ul className="mt-[4px] list-disc space-y-[3px] pl-[14px] text-[11px] leading-[16px] text-[#4b5563]">
                                {summary.overlaps.map((line, i) => (
                                  <li key={i}>{line}</li>
                                ))}
                              </ul>
                            </div>
                            <div>
                              <p className="text-[10px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
                                What differs
                              </p>
                              <ul className="mt-[4px] list-disc space-y-[3px] pl-[14px] text-[11px] leading-[16px] text-[#4b5563]">
                                {summary.differs.map((line, i) => (
                                  <li key={i}>{line}</li>
                                ))}
                              </ul>
                            </div>
                          </div>
                        </div>

                        {/* Grouped 10-Factor Similarity Breakdown */}
                        <div className="border-b border-[#e5e7eb] px-[16px] py-[14px]">
                          <div className="flex items-center justify-between">
                            <p className="text-[12px] font-semibold text-[#111827]">
                              10-Factor similarity breakdown
                            </p>
                            <span className="text-[11px] text-[#4b5563]">
                              Null-safe renormalization
                            </span>
                          </div>
                          <div className="mt-[10px] divide-y divide-[#e5e7eb]">
                            {clusters.map((clusterName, idx) => {
                              const clusterFactors = factorItems.filter(
                                (f) => f.cluster === clusterName
                              );
                              return (
                                <div
                                  key={clusterName}
                                  className={
                                    idx === 0 ? "pb-[10px]" : "py-[10px]"
                                  }
                                >
                                  <p className="mb-[6px] text-[10px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
                                    {clusterName}
                                  </p>
                                  <div className="flex flex-col gap-[7px]">
                                    {clusterFactors.map((factor) => {
                                      const isGraphOffline =
                                        factor.key === "graph_lineage" &&
                                        factor.score === null;
                                      const isMissing =
                                        factor.key !== "graph_lineage" &&
                                        factor.score === null;
                                      const pct =
                                        factor.score !== null
                                          ? Math.round(factor.score * 100)
                                          : 0;
                                      return (
                                        <div
                                          key={factor.key}
                                          className="flex flex-col gap-[3px]"
                                        >
                                          <div className="flex items-center justify-between text-[12px]">
                                            <span className="flex items-center gap-[5px] font-medium text-[#111827]">
                                              {factor.label}
                                              {isGraphOffline && (
                                                <Lock
                                                  aria-hidden="true"
                                                  strokeWidth={1.5}
                                                  className="h-[11px] w-[11px] text-[#4b5563]"
                                                />
                                              )}
                                            </span>
                                            <span className="tabular-nums text-[#4b5563]">
                                              {isGraphOffline
                                                ? "Offline · Neo4j disabled"
                                                : isMissing
                                                  ? "N/A · section missing"
                                                  : `${pct}%`}
                                            </span>
                                          </div>
                                          <div className="h-[5px] w-full overflow-hidden rounded-[3px] bg-[#f3f4f6]">
                                            {!isGraphOffline && !isMissing && (
                                              <div
                                                className="h-full rounded-[3px] bg-[#0f766e]"
                                                style={{ width: `${pct}%` }}
                                              />
                                            )}
                                          </div>
                                        </div>
                                      );
                                    })}
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </div>

                        {/* Side-by-Side Text Comparison + Structured Overlap Tags */}
                        <div className="border-b border-[#e5e7eb] px-[16px] py-[14px]">
                          <div className="flex items-center justify-between gap-2">
                            <p className="text-[12px] font-semibold text-[#111827]">
                              Text comparison
                            </p>
                            {sharedPhrases.length > 0 && (
                              <span className="rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[6px] py-[1px] text-[10px] font-medium tabular-nums text-[#0f766e]">
                                {sharedPhrases.length} shared phrase(s)
                              </span>
                            )}
                          </div>

                          {hasAnyTags && (
                            <div
                              data-testid="match-overlap-tags"
                              className="mt-[8px] space-y-[6px] border-b border-[#e5e7eb] pb-[10px]"
                            >
                              {sharedConcepts.length > 0 && (
                                <div className="flex flex-wrap items-center gap-[4px]">
                                  <span className="mr-[2px] text-[10px] font-semibold uppercase tracking-[0.04em] text-[#4b5563]">
                                    Concepts:
                                  </span>
                                  {sharedConcepts.map((tag) => (
                                    <span
                                      key={`c-${tag}`}
                                      className="rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[6px] py-[1px] text-[10px] font-medium text-[#0f766e]"
                                    >
                                      {tag}
                                    </span>
                                  ))}
                                </div>
                              )}
                              {sharedTools.length > 0 && (
                                <div className="flex flex-wrap items-center gap-[4px]">
                                  <span className="mr-[2px] text-[10px] font-semibold uppercase tracking-[0.04em] text-[#4b5563]">
                                    Tools:
                                  </span>
                                  {sharedTools.map((tag) => (
                                    <span
                                      key={`t-${tag}`}
                                      className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[6px] py-[1px] text-[10px] font-medium text-[#111827]"
                                    >
                                      {tag}
                                    </span>
                                  ))}
                                </div>
                              )}
                              {sharedDatasets.length > 0 && (
                                <div className="flex flex-wrap items-center gap-[4px]">
                                  <span className="mr-[2px] text-[10px] font-semibold uppercase tracking-[0.04em] text-[#4b5563]">
                                    Datasets:
                                  </span>
                                  {sharedDatasets.map((tag) => (
                                    <span
                                      key={`d-${tag}`}
                                      className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[6px] py-[1px] text-[10px] font-medium text-[#111827]"
                                    >
                                      {tag}
                                    </span>
                                  ))}
                                </div>
                              )}
                              {sharedPhrases.length > 0 && (
                                <div className="flex flex-wrap items-center gap-[4px]">
                                  <span className="mr-[2px] text-[10px] font-semibold uppercase tracking-[0.04em] text-[#4b5563]">
                                    Verbatim phrases:
                                  </span>
                                  {sharedPhrases.map((tag) => (
                                    <span
                                      key={`p-${tag}`}
                                      className="rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[6px] py-[1px] text-[10px] font-medium text-[#0f766e]"
                                    >
                                      {tag}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          )}

                          <div className="mt-[10px] flex flex-col gap-[10px]">
                            <div>
                              <p className="text-[11px] font-semibold uppercase tracking-[0.04em] text-[#4b5563]">
                                Problem Statement
                              </p>
                              <div className="mt-[4px] grid grid-cols-1 gap-[8px] sm:grid-cols-2">
                                <div className="rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[8px] text-[11px] leading-[16px] text-[#111827]">
                                  <p className="mb-[3px] text-[10px] font-semibold text-[#4b5563]">
                                    Current Proposal
                                  </p>
                                  <HighlightedExcerpt
                                    text={
                                      selectedMatch.snippets
                                        .source_problem_excerpt
                                    }
                                    phrases={sharedPhrases}
                                  />
                                </div>
                                <div className="rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[8px] text-[11px] leading-[16px] text-[#111827]">
                                  <p className="mb-[3px] text-[10px] font-semibold text-[#4b5563]">
                                    Archive Match
                                  </p>
                                  <HighlightedExcerpt
                                    text={
                                      selectedMatch.snippets
                                        .target_problem_excerpt
                                    }
                                    phrases={sharedPhrases}
                                  />
                                </div>
                              </div>
                            </div>

                            <div>
                              <p className="text-[11px] font-semibold uppercase tracking-[0.04em] text-[#4b5563]">
                                Proposed Solution
                              </p>
                              <div className="mt-[4px] grid grid-cols-1 gap-[8px] sm:grid-cols-2">
                                <div className="rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[8px] text-[11px] leading-[16px] text-[#111827]">
                                  <p className="mb-[3px] text-[10px] font-semibold text-[#4b5563]">
                                    Current Proposal
                                  </p>
                                  <HighlightedExcerpt
                                    text={
                                      selectedMatch.snippets
                                        .source_solution_excerpt
                                    }
                                    phrases={sharedPhrases}
                                  />
                                </div>
                                <div className="rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[8px] text-[11px] leading-[16px] text-[#111827]">
                                  <p className="mb-[3px] text-[10px] font-semibold text-[#4b5563]">
                                    Archive Match
                                  </p>
                                  <HighlightedExcerpt
                                    text={
                                      selectedMatch.snippets
                                        .target_solution_excerpt
                                    }
                                    phrases={sharedPhrases}
                                  />
                                </div>
                              </div>
                            </div>
                          </div>
                        </div>

                        {/* Evaluator Decision Controls (RBAC-Gated) */}
                        <div className="px-[16px] py-[14px]">
                          <p className="text-[12px] font-semibold text-[#111827]">
                            Evaluator decision
                          </p>
                          {isEvaluatorOrAdmin ? (
                            <div className="mt-[8px] flex flex-col gap-[8px]">
                              <textarea
                                rows={2}
                                value={verdictNote}
                                onChange={(e) => setVerdictNote(e.target.value)}
                                placeholder="Optional rationale for audit trail..."
                                aria-label="Verdict rationale note"
                                className="w-full rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] py-[6px] text-[12px] text-[#111827] placeholder:text-[#9ca3af] focus:border-[#2563eb] focus:outline-none"
                              />
                              <div className="flex flex-wrap items-center gap-[8px]">
                                <button
                                  type="button"
                                  disabled={isSavingVerdict}
                                  onClick={() =>
                                    void handleVerdict("evolved_lineage")
                                  }
                                  className="inline-flex h-[32px] items-center gap-[5px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[10px] text-[12px] font-semibold text-[#0f766e] transition hover:bg-[#ccfbf1] disabled:opacity-50"
                                >
                                  <GitBranch
                                    aria-hidden="true"
                                    strokeWidth={1.5}
                                    className="h-[13px] w-[13px]"
                                  />
                                  <span>Mark as Valid Evolution</span>
                                </button>
                                <button
                                  type="button"
                                  disabled={isSavingVerdict}
                                  onClick={() =>
                                    void handleVerdict("duplicate_overlap")
                                  }
                                  className="inline-flex h-[32px] items-center gap-[5px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[10px] text-[12px] font-semibold text-[#991b1b] transition hover:bg-[#fee2e2] disabled:opacity-50"
                                >
                                  <AlertTriangle
                                    aria-hidden="true"
                                    strokeWidth={1.5}
                                    className="h-[13px] w-[13px]"
                                  />
                                  <span>Flag Duplicate Overlap</span>
                                </button>
                                {isAdmin && (
                                  <button
                                    type="button"
                                    disabled={isSavingVerdict}
                                    onClick={() =>
                                      void handleVerdict("distinct")
                                    }
                                    className="inline-flex h-[32px] items-center rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#111827] transition hover:bg-[#fafafa] disabled:opacity-50"
                                  >
                                    Override Verdict
                                  </button>
                                )}
                              </div>
                            </div>
                          ) : (
                            <div className="mt-[6px] rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] px-[10px] py-[8px] text-[12px] text-[#4b5563]">
                              {selectedMatch.verdict_note ? (
                                <p className="text-[#111827]">
                                  {selectedMatch.verdict_note}
                                </p>
                              ) : (
                                <p>
                                  Read-only. Faculty Evaluators and Tenant
                                  Admins record formal overlap or lineage
                                  verdicts.
                                </p>
                              )}
                            </div>
                          )}
                        </div>
                      </>
                    );
                  })()
                ) : (
                  <div className="p-[24px] text-center text-[12px] text-[#4b5563]">
                    Select an archive match to inspect similarity factors and
                    side-by-side text comparisons.
                  </div>
                )}
              </div>
            </div>
          </>
        ) : null}
      </div>
    </section>
  );
}
