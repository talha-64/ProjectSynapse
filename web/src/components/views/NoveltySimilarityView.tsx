import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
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

export function NoveltySimilarityView({
  selectedProposal,
  proposals = [],
  defaultThresholdPct = 15,
  onSelectProposal,
  onNavigate,
}: NoveltySimilarityViewProps) {
  const { activeWorkspace } = useAuth();
  const role = activeWorkspace?.role ?? "student_submitter";
  const isStudent = role === "student_submitter";
  const isEvaluatorOrAdmin =
    role === "faculty_evaluator" || role === "tenant_admin";
  const isAdmin = role === "tenant_admin";

  const activeProposalId = selectedProposal?.id ?? proposals[0]?.id ?? null;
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
                <span className="inline-flex h-[30px] items-center rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium tabular-nums text-[#4b5563]">
                  Min Score: {minThresholdPct}%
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
                                {(match.composite_score * 100).toFixed(1)}%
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
                  <>
                    <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
                      <p className="text-[11px] font-medium uppercase tracking-[0.06em] text-[#4b5563]">
                        Selected archive match
                      </p>
                      <h3 className="mt-[2px] text-[14px] font-semibold text-[#111827]">
                        {selectedMatch.target_code} ·{" "}
                        {selectedMatch.target_title}
                      </h3>
                      {selectedMatch.decided_by_name && (
                        <p className="mt-[2px] text-[11px] text-[#0f766e]">
                          Verdict recorded by {selectedMatch.decided_by_name}
                        </p>
                      )}
                    </div>

                    {/* 5 Similarity Factor Bars */}
                    <div className="border-b border-[#e5e7eb] px-[16px] py-[14px]">
                      <p className="text-[12px] font-semibold text-[#111827]">
                        Similarity factors
                      </p>
                      <div className="mt-[10px] flex flex-col gap-[8px]">
                        {[
                          {
                            label: "Semantic Meaning",
                            pct: Math.round(selectedMatch.semantic_score * 100),
                            note: "Full DNA cosine",
                          },
                          {
                            label: "Problem Statement",
                            pct: Math.round(selectedMatch.problem_score * 100),
                            note: "Problem & solution cosine",
                          },
                          {
                            label: "Architecture",
                            pct: Math.round(
                              selectedMatch.architecture_score * 100
                            ),
                            note: "Architecture embedding",
                          },
                          {
                            label: "Tech Stack",
                            pct: Math.round(
                              selectedMatch.tech_stack_score * 100
                            ),
                            note: "Separate Jaccard overlap",
                          },
                          {
                            label: "Graph Lineage",
                            pct: 0,
                            note: "Pending Neo4j (Slice 3)",
                            locked: true,
                          },
                        ].map((factor) => (
                          <div key={factor.label} className="flex flex-col gap-[3px]">
                            <div className="flex items-center justify-between text-[12px]">
                              <span className="flex items-center gap-[5px] font-medium text-[#111827]">
                                {factor.label}
                                {factor.locked && (
                                  <Lock
                                    aria-hidden="true"
                                    strokeWidth={1.5}
                                    className="h-[11px] w-[11px] text-[#4b5563]"
                                  />
                                )}
                              </span>
                              <span className="tabular-nums text-[#4b5563]">
                                {factor.locked
                                  ? "0% · Pending Neo4j (Slice 3)"
                                  : `${factor.pct}%`}
                              </span>
                            </div>
                            <div className="h-[5px] w-full overflow-hidden rounded-[3px] bg-[#f3f4f6]">
                              <div
                                className="h-full rounded-[3px] bg-[#0f766e]"
                                style={{ width: `${factor.pct}%` }}
                              />
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>

                    {/* Side-by-Side Text Comparison */}
                    <div className="border-b border-[#e5e7eb] px-[16px] py-[14px]">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-[12px] font-semibold text-[#111827]">
                          Text comparison
                        </p>
                        {selectedMatch.snippets.shared_phrases.length > 0 && (
                          <span className="rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[6px] py-[1px] text-[10px] font-medium text-[#0f766e]">
                            {selectedMatch.snippets.shared_phrases.length}{" "}
                            shared phrase(s)
                          </span>
                        )}
                      </div>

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
                                  selectedMatch.snippets.source_problem_excerpt
                                }
                                phrases={selectedMatch.snippets.shared_phrases}
                              />
                            </div>
                            <div className="rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[8px] text-[11px] leading-[16px] text-[#111827]">
                              <p className="mb-[3px] text-[10px] font-semibold text-[#4b5563]">
                                Archive Match
                              </p>
                              <HighlightedExcerpt
                                text={
                                  selectedMatch.snippets.target_problem_excerpt
                                }
                                phrases={selectedMatch.snippets.shared_phrases}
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
                                  selectedMatch.snippets.source_solution_excerpt
                                }
                                phrases={selectedMatch.snippets.shared_phrases}
                              />
                            </div>
                            <div className="rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[8px] text-[11px] leading-[16px] text-[#111827]">
                              <p className="mb-[3px] text-[10px] font-semibold text-[#4b5563]">
                                Archive Match
                              </p>
                              <HighlightedExcerpt
                                text={
                                  selectedMatch.snippets.target_solution_excerpt
                                }
                                phrases={selectedMatch.snippets.shared_phrases}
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
                                onClick={() => void handleVerdict("distinct")}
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
                              Read-only. Faculty Evaluators and Tenant Admins
                              record formal overlap or lineage verdicts.
                            </p>
                          )}
                        </div>
                      )}
                    </div>
                  </>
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
