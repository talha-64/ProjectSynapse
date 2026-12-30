import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Lock,
  RotateCcw,
  SlidersHorizontal,
} from "lucide-react";
import {
  applyCalibrationWeights,
  fetchCalibrationConfig,
  updateCalibrationDraft,
  type CalibrationConfig,
  type FactorKey,
} from "../api/similarity";
import { ApiError } from "../api/client";

interface CalibrationPanelProps {
  canEdit: boolean;
  onApplied?: (replayedCount: number) => void;
}

type DraftPct = Record<FactorKey, number>;

const DEFAULT_DRAFT_PCT: DraftPct = {
  semantic: 20,
  problem_statement: 15,
  proposed_solution: 15,
  objectives: 10,
  research_questions: 5,
  key_features: 10,
  architecture: 10,
  tech_stack: 10,
  datasets_inputs: 5,
  graph_lineage: 0,
};

function toPct(w: CalibrationConfig["draft_weights"]): DraftPct {
  return {
    semantic: Math.round((w.semantic ?? 0) * 100),
    problem_statement: Math.round((w.problem_statement ?? 0) * 100),
    proposed_solution: Math.round((w.proposed_solution ?? 0) * 100),
    objectives: Math.round((w.objectives ?? 0) * 100),
    research_questions: Math.round((w.research_questions ?? 0) * 100),
    key_features: Math.round((w.key_features ?? 0) * 100),
    architecture: Math.round((w.architecture ?? 0) * 100),
    tech_stack: Math.round((w.tech_stack ?? 0) * 100),
    datasets_inputs: Math.round((w.datasets_inputs ?? 0) * 100),
    graph_lineage: Math.round((w.graph_lineage ?? 0) * 100),
  };
}

function toWeightsPayload(draft: DraftPct, graphLocked: boolean) {
  return {
    semantic: draft.semantic / 100,
    problem_statement: draft.problem_statement / 100,
    proposed_solution: draft.proposed_solution / 100,
    objectives: draft.objectives / 100,
    research_questions: draft.research_questions / 100,
    key_features: draft.key_features / 100,
    architecture: draft.architecture / 100,
    tech_stack: draft.tech_stack / 100,
    datasets_inputs: draft.datasets_inputs / 100,
    graph_lineage: graphLocked ? 0 : draft.graph_lineage / 100,
  };
}

export function CalibrationPanel({
  canEdit,
  onApplied,
}: CalibrationPanelProps) {
  const [config, setConfig] = useState<CalibrationConfig | null>(null);
  const [draft, setDraft] = useState<DraftPct>(DEFAULT_DRAFT_PCT);
  const [isLoading, setIsLoading] = useState(true);
  const [isSavingDraft, setIsSavingDraft] = useState(false);
  const [isApplying, setIsApplying] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadConfig = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await fetchCalibrationConfig();
      setConfig(data);
      setDraft(toPct(data.draft_weights));
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Unable to load workspace calibration weights."
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadConfig();
  }, [loadConfig]);

  const graphLocked = config?.graph_lineage_locked ?? true;

  const totalPct =
    draft.semantic +
    draft.problem_statement +
    draft.proposed_solution +
    draft.objectives +
    draft.research_questions +
    draft.key_features +
    draft.architecture +
    draft.tech_stack +
    draft.datasets_inputs +
    (graphLocked ? 0 : draft.graph_lineage);
  const isValidTotal = totalPct === 100;

  const setFactor = (key: FactorKey, raw: number) => {
    if (key === "graph_lineage" && graphLocked) return;
    const clamped = Math.max(
      0,
      Math.min(100, Math.round(Number.isNaN(raw) ? 0 : raw))
    );
    setDraft((prev) => ({ ...prev, [key]: clamped }));
    setNotice(null);
    setError(null);
  };

  const handleResetDraft = () => {
    if (!config) return;
    setDraft(toPct(config.active_weights));
    setNotice("Draft reset to currently active weights.");
    setError(null);
  };

  const handleSaveDraft = async () => {
    if (!canEdit || !isValidTotal) return;
    setIsSavingDraft(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await updateCalibrationDraft(
        toWeightsPayload(draft, graphLocked)
      );
      setConfig(updated);
      setDraft(toPct(updated.draft_weights));
      setNotice("Draft weights saved. Replay is pending until you apply.");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to save draft calibration weights."
      );
    } finally {
      setIsSavingDraft(false);
    }
  };

  const handleApply = async () => {
    if (!canEdit || !isValidTotal) return;
    setIsApplying(true);
    setError(null);
    setNotice(null);
    try {
      await updateCalibrationDraft(toWeightsPayload(draft, graphLocked));
      const result = await applyCalibrationWeights();
      setConfig(result.config);
      setDraft(toPct(result.config.active_weights));
      setNotice(
        `Applied calibration v${result.config.version} and replayed ${result.replayed_proposals} proposal(s).`
      );
      onApplied?.(result.replayed_proposals);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to apply calibration weights."
      );
    } finally {
      setIsApplying(false);
    }
  };

  const rows: Array<{
    key: FactorKey;
    label: string;
    helper: string;
    locked?: boolean;
  }> = [
    {
      key: "semantic",
      label: "Semantic DNA",
      helper: "Full Proposal DNA pgvector HNSW cosine similarity",
    },
    {
      key: "problem_statement",
      label: "Problem Statement",
      helper: "Problem Statement section embedding cosine",
    },
    {
      key: "proposed_solution",
      label: "Proposed Solution",
      helper: "Proposed Solution section embedding cosine",
    },
    {
      key: "objectives",
      label: "Objectives",
      helper: "Project objectives section embedding cosine",
    },
    {
      key: "research_questions",
      label: "Research Questions",
      helper: "Research questions section embedding cosine",
    },
    {
      key: "key_features",
      label: "Key Features",
      helper: "Core deliverables & features embedding cosine",
    },
    {
      key: "architecture",
      label: "Architecture",
      helper: "System architecture summary embedding cosine",
    },
    {
      key: "tech_stack",
      label: "Tech Stack",
      helper: "Normalized Jaccard technology set overlap",
    },
    {
      key: "datasets_inputs",
      label: "Datasets & Inputs",
      helper: "Hybrid Jaccard + embedding similarity on datasets/inputs",
    },
    {
      key: "graph_lineage",
      label: "Graph Lineage",
      helper:
        config?.graph_lineage_note ?? "Neo4j disabled (NEO4J_ENABLED=false)",
      locked: graphLocked,
    },
  ];

  return (
    <div
      aria-label="Calibrate similarity weights"
      className="flex flex-col justify-between rounded-[8px] border border-[#e5e7eb] bg-white"
    >
      <div className="flex flex-col gap-[16px] p-[20px]">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h2 className="text-[18px] font-semibold leading-[24px] tracking-[-0.02em] text-[#111827]">
              Calibrate similarity weights
            </h2>
            <p className="mt-[2px] text-[12px] leading-[18px] text-[#4b5563]">
              Adjust the 10-factor draft weights before applying them to the
              workspace similarity model.
            </p>
          </div>
          {config && (
            <span className="shrink-0 rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[8px] py-[2px] text-[11px] font-semibold tabular-nums text-[#4b5563]">
              v{config.version}
            </span>
          )}
        </div>

        {isLoading ? (
          <p className="py-[16px] text-[12px] text-[#4b5563]">
            Loading workspace calibration configuration...
          </p>
        ) : (
          <>
            <div className="divide-y divide-[#e5e7eb] border-y border-[#e5e7eb]">
              {rows.map((row) => {
                const value = row.locked ? 0 : draft[row.key];
                const disabled = !canEdit || Boolean(row.locked);
                return (
                  <div
                    key={row.key}
                    className="flex flex-col gap-[6px] py-[8px] sm:flex-row sm:items-center sm:gap-[10px]"
                  >
                    <div className="min-w-0 sm:w-[172px] sm:shrink-0">
                      <div className="flex items-center gap-[6px]">
                        <span className="text-[12px] font-medium leading-[16px] text-[#111827]">
                          {row.label}
                        </span>
                        {row.locked && (
                          <Lock
                            aria-hidden="true"
                            strokeWidth={1.5}
                            className="h-[12px] w-[12px] text-[#4b5563]"
                          />
                        )}
                      </div>
                      <p className="text-[11px] leading-[15px] text-[#4b5563]">
                        {row.helper}
                      </p>
                    </div>

                    <div className="flex flex-1 items-center gap-[10px]">
                      <input
                        type="range"
                        min={0}
                        max={100}
                        value={value}
                        disabled={disabled}
                        aria-label={`${row.label} slider`}
                        onChange={(e) =>
                          setFactor(row.key, Number(e.target.value))
                        }
                        className="h-[4px] flex-1 cursor-pointer accent-[#0f766e] disabled:cursor-not-allowed disabled:opacity-50"
                      />
                      <div className="flex h-[30px] w-[62px] shrink-0 items-center justify-center rounded-[6px] border border-[#e5e7eb] bg-white px-[6px]">
                        <input
                          type="number"
                          min={0}
                          max={100}
                          value={value}
                          disabled={disabled}
                          aria-label={`${row.label} percentage`}
                          onChange={(e) =>
                            setFactor(row.key, Number(e.target.value))
                          }
                          className="w-[34px] bg-transparent text-right text-[12px] font-semibold tabular-nums text-[#111827] focus:outline-none disabled:text-[#4b5563]"
                        />
                        <span className="ml-[2px] text-[11px] font-medium text-[#4b5563]">
                          %
                        </span>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* Live Normalized Weight Total */}
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-[6px]">
                {isValidTotal ? (
                  <CheckCircle2
                    aria-hidden="true"
                    strokeWidth={1.5}
                    className="h-[15px] w-[15px] text-[#0f766e]"
                  />
                ) : (
                  <AlertCircle
                    aria-hidden="true"
                    strokeWidth={1.5}
                    className="h-[15px] w-[15px] text-[#b91c1c]"
                  />
                )}
                <span className="text-[13px] font-semibold text-[#111827]">
                  Normalized weight total
                </span>
              </div>
              <span
                className={`text-[15px] font-semibold tabular-nums ${
                  isValidTotal ? "text-[#0f766e]" : "text-[#b91c1c]"
                }`}
              >
                {totalPct}%
              </span>
            </div>

            {!isValidTotal && (
              <p
                role="alert"
                className="rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[10px] py-[8px] text-[12px] text-[#991b1b]"
              >
                Calibration weights must sum to exactly 100% (currently{" "}
                <span className="font-semibold tabular-nums">{totalPct}%</span>
                ).
              </p>
            )}

            {/* Draft Impact Preview */}
            <div className="flex flex-col gap-[8px] border-t border-[#e5e7eb] pt-[12px]">
              <div className="flex items-center justify-between gap-2">
                <h3 className="text-[14px] font-semibold text-[#111827]">
                  Draft impact
                </h3>
                {config?.replay_pending ? (
                  <span className="rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[7px] py-[2px] text-[11px] font-medium text-[#0f766e]">
                    Replay pending
                  </span>
                ) : (
                  <span className="rounded-[4px] bg-[#f3f4f6] px-[7px] py-[2px] text-[11px] font-medium text-[#4b5563]">
                    Synced with live
                  </span>
                )}
              </div>

              <div className="flex items-baseline gap-[8px]">
                <span className="text-[22px] font-semibold tabular-nums text-[#111827]">
                  {config?.flagged_count_current ?? 0}
                </span>
                <span className="text-[12px] text-[#4b5563]">
                  currently flagged archive match(es)
                </span>
              </div>
              <p className="text-[12px] leading-[18px] text-[#4b5563]">
                Draft estimate:{" "}
                <span className="font-semibold tabular-nums text-[#111827]">
                  {config?.flagged_count_current ?? 0} →{" "}
                  {config?.flagged_count_draft_estimate ?? 0}
                </span>{" "}
                flagged matches.{" "}
                {config?.replay_pending
                  ? "Replay is pending; live scores are unchanged until applied."
                  : "Live scores reflect active calibration weights."}
              </p>
            </div>

            {error && (
              <p
                role="alert"
                className="rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[10px] py-[8px] text-[12px] text-[#991b1b]"
              >
                {error}
              </p>
            )}
            {notice && (
              <p className="rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[10px] py-[8px] text-[12px] text-[#0f766e]">
                {notice}
              </p>
            )}
          </>
        )}
      </div>

      {/* Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-[8px] border-t border-[#e5e7eb] px-[20px] py-[14px]">
        {canEdit ? (
          <>
            <div className="flex items-center gap-[8px]">
              <button
                type="button"
                onClick={handleResetDraft}
                disabled={isLoading || isSavingDraft || isApplying}
                className="inline-flex h-[34px] items-center gap-[6px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#111827] transition hover:bg-[#fafafa] disabled:opacity-50"
              >
                <RotateCcw
                  aria-hidden="true"
                  strokeWidth={1.5}
                  className="h-[13px] w-[13px]"
                />
                <span>Reset draft</span>
              </button>
              <button
                type="button"
                onClick={() => void handleSaveDraft()}
                disabled={!isValidTotal || isLoading || isSavingDraft || isApplying}
                className="inline-flex h-[34px] items-center rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#111827] transition hover:bg-[#fafafa] disabled:opacity-50"
              >
                {isSavingDraft ? "Saving..." : "Save Draft"}
              </button>
            </div>
            <button
              type="button"
              onClick={() => void handleApply()}
              disabled={!isValidTotal || isLoading || isSavingDraft || isApplying}
              className="inline-flex h-[34px] items-center gap-[6px] rounded-[6px] bg-[#2563eb] px-[12px] text-[12px] font-semibold text-white transition hover:bg-[#1d4ed8] disabled:opacity-50"
            >
              <SlidersHorizontal
                aria-hidden="true"
                strokeWidth={1.5}
                className="h-[13px] w-[13px]"
              />
              <span>
                {isApplying ? "Replaying..." : "Apply Calibrated Weights"}
              </span>
            </button>
          </>
        ) : (
          <p className="text-[12px] text-[#4b5563]">
            Read-only view. Only Faculty Evaluators and Tenant Admins can adjust
            or apply calibration weights.
          </p>
        )}
      </div>
    </div>
  );
}
