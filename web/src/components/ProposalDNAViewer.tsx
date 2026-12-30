import { useRef, useState } from "react";
import { AlertCircle, ArrowLeft, ChevronDown, ChevronRight, Trash2 } from "lucide-react";
import downloadIcon from "../assets/figma/download.svg";
import infoTealIcon from "../assets/figma/info-teal.svg";
import shieldVerifiedIcon from "../assets/figma/shield-verified.svg";
import type { ProposalDetail } from "../types/proposal";
import { ProposalStatusBadge } from "./ProposalStatusBadge";

export interface ProposalDNAViewerProps {
  proposal: ProposalDetail | null;
  onExportDna?: () => void;
  onBackToList?: () => void;
  canDelete?: boolean;
  onDeleteProposal?: (proposalId: string, reason?: string) => Promise<void>;
}

type SectionKey =
  | "problem"
  | "solution"
  | "objectives"
  | "research"
  | "features"
  | "tech"
  | "datasets"
  | "architecture";

const JUMP_SECTIONS: Array<{ key: SectionKey; label: string }> = [
  { key: "problem", label: "Problem" },
  { key: "solution", label: "Solution" },
  { key: "objectives", label: "Objectives" },
  { key: "tech", label: "Tech Stack" },
  { key: "datasets", label: "Datasets" },
  { key: "architecture", label: "Architecture" },
];

const INITIAL_COLLAPSED: Record<SectionKey, boolean> = {
  problem: false,
  solution: false,
  objectives: false,
  research: false,
  features: false,
  tech: false,
  datasets: false,
  architecture: false,
};

export function ProposalDNAViewer({
  proposal,
  onExportDna,
  onBackToList,
  canDelete = false,
  onDeleteProposal,
}: ProposalDNAViewerProps) {
  const [confirmDeleteOpen, setConfirmDeleteOpen] = useState(false);
  const [deleteReason, setDeleteReason] = useState("");
  const [isDeleting, setIsDeleting] = useState(false);
  const sectionRefs = useRef<Record<SectionKey, HTMLElement | null>>({
    problem: null,
    solution: null,
    objectives: null,
    research: null,
    features: null,
    tech: null,
    datasets: null,
    architecture: null,
  });

  const [collapsed, setCollapsed] =
    useState<Record<SectionKey, boolean>>(INITIAL_COLLAPSED);

  const allCollapsed = Object.values(collapsed).every(Boolean);

  const toggleAllSections = () => {
    const nextValue = !allCollapsed;
    setCollapsed({
      problem: nextValue,
      solution: nextValue,
      objectives: nextValue,
      research: nextValue,
      features: nextValue,
      tech: nextValue,
      datasets: nextValue,
      architecture: nextValue,
    });
  };

  const toggleSection = (key: SectionKey) => {
    setCollapsed((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const handleJumpToSection = (key: SectionKey) => {
    setCollapsed((prev) => ({ ...prev, [key]: false }));
    const scrollTarget = () => {
      sectionRefs.current[key]?.scrollIntoView?.({
        block: "nearest",
        behavior: "smooth",
      });
    };
    if (typeof requestAnimationFrame === "function") {
      requestAnimationFrame(scrollTarget);
    } else {
      scrollTarget();
    }
  };

  if (!proposal) {
    return (
      <article
        aria-label="Proposal DNA inspector"
        className="flex h-full min-h-0 w-full flex-col overflow-hidden bg-white"
      >
        <div className="flex min-h-0 flex-1 flex-col items-center justify-center overflow-y-auto p-6 text-center lg:p-8">
          <div className="flex w-full max-w-md flex-col items-center justify-center rounded-[8px] border border-dashed border-[#c7cdd6] bg-[#fafafa] p-10">
            <p className="text-[12px] font-semibold leading-[20px] text-[#0f766e]">
              Proposal DNA
            </p>
            <h3 className="mt-1 text-[16px] font-semibold leading-[24px] text-[#111827]">
              No Proposal Selected
            </h3>
            <p className="mt-1 text-[13px] leading-[18px] text-[#4b5563]">
              Upload a PDF or DOCX proposal on the left, or select an existing
              submission to inspect its extracted Proposal DNA.
            </p>
            {onBackToList && (
              <button
                type="button"
                onClick={onBackToList}
                className="mt-4 inline-flex items-center gap-1.5 rounded-[6px] border border-[#e5e7eb] bg-white px-3 py-1.5 text-[12px] font-medium text-[#0f766e] hover:bg-[#f0fdfa] lg:hidden"
              >
                <ArrowLeft aria-hidden="true" className="h-3.5 w-3.5" />
                <span>Back to submissions</span>
              </button>
            )}
          </div>
        </div>
      </article>
    );
  }

  const dna = proposal.dna;
  const warnings = dna?.extraction_metadata.warnings ?? [];
  const skippedPages = dna?.extraction_metadata.skipped_boilerplate_pages ?? [];
  const hasExtractionNotes = warnings.length > 0 || skippedPages.length > 0;
  const noteCount = warnings.length + (skippedPages.length > 0 ? 1 : 0);

  return (
    <article
      aria-label="Proposal DNA inspector"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-white lg:overflow-hidden"
    >
      {/* Anchored / Compact DNA Header */}
      <header className="shrink-0 border-b border-[#e5e7eb] bg-white px-[20px] py-[12px] lg:px-[32px] lg:py-[14px]">
        <div className="flex flex-col gap-[8px]">
          {onBackToList && (
            <div>
              <button
                type="button"
                onClick={onBackToList}
                className="inline-flex items-center gap-[6px] text-[12px] font-medium text-[#0f766e] hover:underline lg:hidden"
              >
                <ArrowLeft aria-hidden="true" className="h-[14px] w-[14px]" />
                <span>Back to submissions</span>
              </button>
            </div>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="text-[12px] font-semibold leading-[20px] text-[#0f766e]">
              Proposal DNA
            </p>

            <div className="flex flex-wrap items-center gap-[8px]">
              {proposal.status === "DNA_EXTRACTED" ? (
                <span
                  title={`SHA-256: ${proposal.sha256_hash}`}
                  className="inline-flex shrink-0 items-center gap-[6px] whitespace-nowrap rounded-[4px] bg-[#ecfdf5] px-[8px] py-[3px] text-[11px] font-semibold leading-[16px] text-[#065f46]"
                >
                  <img
                    src={shieldVerifiedIcon}
                    alt=""
                    aria-hidden="true"
                    className="h-[13px] w-[13px] shrink-0"
                  />
                  <span>DNA Extracted · SHA-256 Verified</span>
                </span>
              ) : (
                <ProposalStatusBadge status={proposal.status} />
              )}

              {dna && onExportDna && (
                <button
                  type="button"
                  onClick={onExportDna}
                  className="inline-flex h-[26px] items-center gap-[6px] rounded-[6px] border border-[#e5e7eb] bg-white px-[8px] text-[11px] font-semibold leading-[16px] text-[#111827] transition hover:bg-[#fafafa]"
                >
                  <img
                    src={downloadIcon}
                    alt=""
                    aria-hidden="true"
                    className="h-[13px] w-[13px] shrink-0"
                  />
                  <span>Export DNA JSON</span>
                </button>
              )}

              {dna && (
                <button
                  type="button"
                  onClick={toggleAllSections}
                  className="inline-flex h-[26px] items-center rounded-[6px] border border-[#e5e7eb] bg-white px-[8px] text-[11px] font-medium leading-[16px] text-[#4b5563] transition hover:bg-[#fafafa] hover:text-[#111827]"
                >
                  {allCollapsed ? "Expand all" : "Collapse all"}
                </button>
              )}

              {canDelete && onDeleteProposal && (
                <button
                  type="button"
                  onClick={() => {
                    setDeleteReason("");
                    setConfirmDeleteOpen(true);
                  }}
                  className="inline-flex h-[26px] items-center gap-[5px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[8px] text-[11px] font-semibold leading-[16px] text-[#991b1b] transition hover:bg-[#fee2e2]"
                >
                  <Trash2
                    aria-hidden="true"
                    strokeWidth={1.5}
                    className="h-[12px] w-[12px]"
                  />
                  <span>Delete</span>
                </button>
              )}
            </div>
          </div>

          {confirmDeleteOpen && canDelete && onDeleteProposal && (
            <div
              role="dialog"
              aria-label="Confirm proposal deletion"
              className="mt-[4px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] p-[12px] text-[12px]"
            >
              <p className="font-semibold text-[#991b1b]">
                Permanently delete &ldquo;{proposal.dna?.title || proposal.original_filename}&rdquo;?
              </p>
              <p className="mt-[2px] text-[11px] text-[#7f1d1d]">
                This removes the proposal record, extracted DNA, section embeddings,
                similarity matches, stored PDF, and recalculates affected peer novelty scores.
              </p>
              <input
                type="text"
                aria-label="Deletion reason"
                value={deleteReason}
                onChange={(e) => setDeleteReason(e.target.value)}
                placeholder="Optional reason for audit log..."
                className="mt-[8px] h-[30px] w-full rounded-[6px] border border-[#fecaca] bg-white px-[8px] text-[12px] text-[#111827] placeholder:text-[#9ca3af] focus:border-[#991b1b] focus:outline-none"
              />
              <div className="mt-[8px] flex items-center justify-end gap-[8px]">
                <button
                  type="button"
                  disabled={isDeleting}
                  onClick={() => setConfirmDeleteOpen(false)}
                  className="h-[28px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[11px] font-medium text-[#4b5563] hover:text-[#111827]"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  disabled={isDeleting}
                  onClick={async () => {
                    setIsDeleting(true);
                    try {
                      await onDeleteProposal(proposal.id, deleteReason.trim() || undefined);
                      setConfirmDeleteOpen(false);
                      setDeleteReason("");
                    } finally {
                      setIsDeleting(false);
                    }
                  }}
                  className="h-[28px] rounded-[6px] bg-[#991b1b] px-[10px] text-[11px] font-semibold text-white hover:bg-[#7f1d1d] disabled:opacity-50"
                >
                  {isDeleting ? "Deleting..." : "Confirm Delete"}
                </button>
              </div>
            </div>
          )}

          {dna && (
            <div
              aria-label="DNA section navigation"
              className="flex flex-wrap items-center gap-[6px]"
            >
              {JUMP_SECTIONS.map((sec) => (
                <button
                  key={sec.key}
                  type="button"
                  onClick={() => handleJumpToSection(sec.key)}
                  className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[8px] py-[2px] text-[11px] font-medium leading-[16px] text-[#4b5563] transition hover:border-[#0f766e] hover:text-[#0f766e]"
                >
                  {sec.label}
                </button>
              ))}
            </div>
          )}
        </div>
      </header>

      {/* DNA Content: unified scroll on < lg, independent scroll pane on lg+ */}
      <div
        data-testid="dna-inspector-scroll"
        className="px-[20px] py-[16px] lg:min-h-0 lg:flex-1 lg:overflow-y-auto lg:overscroll-contain lg:px-[32px]"
      >
        <div className="flex w-full flex-col gap-[12px]">
          {/* Proposal Title & Metadata */}
          <div className="flex flex-col gap-[6px]">
            <h1 className="text-[22px] font-semibold leading-[28px] tracking-[-0.024em] text-[#111827] sm:text-[28px] sm:leading-[34px]">
              {dna?.title || proposal.original_filename}
            </h1>

            {(proposal.uploaded_by_name ||
              proposal.team_name ||
              proposal.supervisor_name) && (
              <p
                data-testid="dna-shared-attribution"
                className="text-[12px] font-medium leading-[18px] text-[#0f766e]"
              >
                {[
                  proposal.uploaded_by_name
                    ? `Uploaded by ${proposal.uploaded_by_name}`
                    : null,
                  proposal.team_name,
                  proposal.supervisor_name
                    ? `Supervisor: ${proposal.supervisor_name}`
                    : proposal.team_name
                      ? "Supervisor: Not assigned"
                      : null,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            )}

            <p className="text-[13px] font-normal leading-[18px] text-[#4b5563]">
              {dna?.domain ? (
                <>
                  <span>{dna.domain}</span>
                  {" · "}
                </>
              ) : null}
              <span>{proposal.original_filename}</span>
              {proposal.page_count ? ` · ${proposal.page_count} pages` : ""}
              {" · "}
              {(proposal.file_size_bytes / 1024).toFixed(1)} KB
            </p>

            {dna && (
              <div className="flex w-full flex-col text-[12px] leading-[18px] text-[#4b5563]">
                <p>
                  <span className="font-medium text-[#111827]">Team:</span>{" "}
                  {dna.authors.length > 0 ? (
                    dna.authors.map((author, idx) => (
                      <span key={`${author.name}-${idx}`}>
                        {idx > 0 ? ", " : ""}
                        <span>{author.name}</span>
                        {author.identifier && (
                          <>
                            {" "}
                            <span className="font-mono text-[#4b5563]">
                              ({author.identifier})
                            </span>
                          </>
                        )}
                      </span>
                    ))
                  ) : (
                    <span>Not detected</span>
                  )}
                </p>
                <p>
                  <span className="font-medium text-[#111827]">
                    Supervisor:
                  </span>{" "}
                  <span>{dna.supervisor || "Not detected"}</span>
                  <span aria-hidden="true" className="mx-2 text-[#9ca3af]">
                    ·
                  </span>
                  <span className="font-medium text-[#111827]">Session:</span>{" "}
                  <span>{dna.session_or_term || "Not specified"}</span>
                </p>
              </div>
            )}
          </div>
          {/* Failure Alert */}
          {proposal.status === "FAILED" && (
            <div
              role="alert"
              className="flex items-start gap-[10px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#991b1b]"
            >
              <AlertCircle
                aria-hidden="true"
                className="mt-0.5 h-[15px] w-[15px] shrink-0"
              />
              <div>
                <p className="font-semibold">Ingestion Failed</p>
                <p className="mt-0.5">
                  {proposal.error_message ||
                    "An unknown error occurred during parsing."}
                </p>
              </div>
            </div>
          )}

          {/* Extraction Note Banner */}
          {dna && hasExtractionNotes && (
            <div className="flex w-full items-start gap-[10px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[8px] text-[12px] leading-[20px] text-[#0f766e]">
              <img
                src={infoTealIcon}
                alt=""
                aria-hidden="true"
                className="mt-[2px] h-[15px] w-[15px] shrink-0"
              />
              <div className="min-w-0 flex-1">
                <span className="font-semibold">
                  {noteCount} extraction {noteCount === 1 ? "note" : "notes"}:
                </span>{" "}
                {warnings.map((warning, idx) => (
                  <span key={idx}>
                    {idx > 0 ? " · " : ""}
                    <span>{warning}</span>
                  </span>
                ))}
                {skippedPages.length > 0 && (
                  <span>
                    {warnings.length > 0 ? " · " : ""}
                    Boilerplate pages excluded automatically (p.{" "}
                    {skippedPages.join(", ")}).
                  </span>
                )}
              </div>
            </div>
          )}

          {/* Extracted proposal sections */}
          {dna && (
            <div className="flex w-full flex-col">
              {/* Problem Statement */}
              <div className="h-px w-full bg-[#e5e7eb]" />
              <section
                ref={(el) => {
                  sectionRefs.current.problem = el;
                }}
                className="flex flex-col gap-[4px] py-[10px]"
              >
                <button
                  type="button"
                  aria-expanded={!collapsed.problem}
                  onClick={() => toggleSection("problem")}
                  className="flex w-full items-center justify-between text-left"
                >
                  <h3 className="text-[14px] font-semibold leading-[20px] text-[#111827]">
                    Problem Statement
                  </h3>
                  {collapsed.problem ? (
                    <ChevronRight
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  ) : (
                    <ChevronDown
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  )}
                </button>
                {!collapsed.problem && (
                  <p className="text-[13px] font-normal leading-[18px] text-[#4b5563]">
                    {dna.problem_statement}
                  </p>
                )}
              </section>

              {/* Proposed Solution */}
              <div className="h-px w-full bg-[#e5e7eb]" />
              <section
                ref={(el) => {
                  sectionRefs.current.solution = el;
                }}
                className="flex flex-col gap-[4px] py-[10px]"
              >
                <button
                  type="button"
                  aria-expanded={!collapsed.solution}
                  onClick={() => toggleSection("solution")}
                  className="flex w-full items-center justify-between text-left"
                >
                  <h3 className="text-[14px] font-semibold leading-[20px] text-[#111827]">
                    Proposed Solution
                  </h3>
                  {collapsed.solution ? (
                    <ChevronRight
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  ) : (
                    <ChevronDown
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  )}
                </button>
                {!collapsed.solution && (
                  <p className="text-[13px] font-normal leading-[18px] text-[#4b5563]">
                    {dna.proposed_solution}
                  </p>
                )}
              </section>

              {/* Objectives */}
              <div className="h-px w-full bg-[#e5e7eb]" />
              <section
                ref={(el) => {
                  sectionRefs.current.objectives = el;
                }}
                className="flex flex-col gap-[4px] py-[10px]"
              >
                <button
                  type="button"
                  aria-expanded={!collapsed.objectives}
                  onClick={() => toggleSection("objectives")}
                  className="flex w-full items-center justify-between text-left"
                >
                  <h3 className="text-[14px] font-semibold leading-[20px] text-[#111827]">
                    Objectives
                  </h3>
                  {collapsed.objectives ? (
                    <ChevronRight
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  ) : (
                    <ChevronDown
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  )}
                </button>
                {!collapsed.objectives &&
                  (dna.objectives.length > 0 ? (
                    <ol className="flex flex-col gap-[2px]">
                      {dna.objectives.map((obj, idx) => (
                        <li
                          key={idx}
                          className="flex items-start gap-[8px] leading-[18px]"
                        >
                          <span className="w-[16px] shrink-0 text-[12px] font-semibold text-[#111827]">
                            {idx + 1}.
                          </span>
                          <span className="min-w-0 flex-1 text-[13px] font-normal text-[#4b5563]">
                            {obj}
                          </span>
                        </li>
                      ))}
                    </ol>
                  ) : (
                    <p className="text-[12px] text-[#9ca3af]">None detected</p>
                  ))}
              </section>

              {/* Research Questions */}
              {dna.research_questions.length > 0 && (
                <>
                  <div className="h-px w-full bg-[#e5e7eb]" />
                  <section
                    ref={(el) => {
                      sectionRefs.current.research = el;
                    }}
                    className="flex flex-col gap-[4px] py-[10px]"
                  >
                    <button
                      type="button"
                      aria-expanded={!collapsed.research}
                      onClick={() => toggleSection("research")}
                      className="flex w-full items-center justify-between text-left"
                    >
                      <h3 className="text-[14px] font-semibold leading-[20px] text-[#111827]">
                        Research Questions
                      </h3>
                      {collapsed.research ? (
                        <ChevronRight
                          aria-hidden="true"
                          className="h-4 w-4 text-[#9ca3af]"
                        />
                      ) : (
                        <ChevronDown
                          aria-hidden="true"
                          className="h-4 w-4 text-[#9ca3af]"
                        />
                      )}
                    </button>
                    {!collapsed.research && (
                      <ol className="flex flex-col gap-[2px]">
                        {dna.research_questions.map((rq, idx) => (
                          <li
                            key={idx}
                            className="flex items-start gap-[8px] leading-[18px]"
                          >
                            <span className="w-[16px] shrink-0 text-[12px] font-semibold text-[#111827]">
                              {idx + 1}.
                            </span>
                            <span className="min-w-0 flex-1 text-[13px] font-normal text-[#4b5563]">
                              {rq}
                            </span>
                          </li>
                        ))}
                      </ol>
                    )}
                  </section>
                </>
              )}

              {/* Key Features */}
              {dna.key_features.length > 0 && (
                <>
                  <div className="h-px w-full bg-[#e5e7eb]" />
                  <section
                    ref={(el) => {
                      sectionRefs.current.features = el;
                    }}
                    className="flex flex-col gap-[4px] py-[10px]"
                  >
                    <button
                      type="button"
                      aria-expanded={!collapsed.features}
                      onClick={() => toggleSection("features")}
                      className="flex w-full items-center justify-between text-left"
                    >
                      <h3 className="text-[14px] font-semibold leading-[20px] text-[#111827]">
                        Key Features
                      </h3>
                      {collapsed.features ? (
                        <ChevronRight
                          aria-hidden="true"
                          className="h-4 w-4 text-[#9ca3af]"
                        />
                      ) : (
                        <ChevronDown
                          aria-hidden="true"
                          className="h-4 w-4 text-[#9ca3af]"
                        />
                      )}
                    </button>
                    {!collapsed.features &&
                      (dna.key_features.length === 1 ? (
                        <p className="text-[13px] font-normal leading-[18px] text-[#4b5563]">
                          {dna.key_features[0]}
                        </p>
                      ) : (
                        <ul className="list-disc space-y-0.5 pl-4 text-[13px] font-normal leading-[18px] text-[#4b5563]">
                          {dna.key_features.map((feat, idx) => (
                            <li key={idx}>{feat}</li>
                          ))}
                        </ul>
                      ))}
                  </section>
                </>
              )}

              {/* Tech Stack */}
              <div className="h-px w-full bg-[#e5e7eb]" />
              <section
                ref={(el) => {
                  sectionRefs.current.tech = el;
                }}
                className="flex flex-col gap-[6px] py-[10px]"
              >
                <button
                  type="button"
                  aria-expanded={!collapsed.tech}
                  onClick={() => toggleSection("tech")}
                  className="flex w-full items-center justify-between text-left"
                >
                  <h3 className="text-[14px] font-semibold leading-[20px] text-[#111827]">
                    Tech Stack
                  </h3>
                  {collapsed.tech ? (
                    <ChevronRight
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  ) : (
                    <ChevronDown
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  )}
                </button>
                {!collapsed.tech &&
                  (dna.tech_stack.length > 0 ? (
                    <div className="flex flex-wrap items-center gap-[6px]">
                      {dna.tech_stack.map((tech) => (
                        <span
                          key={tech}
                          className="inline-flex items-center rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[8px] py-[3px] text-[11px] font-medium leading-[16px] text-[#111827]"
                        >
                          {tech}
                        </span>
                      ))}
                    </div>
                  ) : (
                    <p className="text-[12px] text-[#9ca3af]">None detected</p>
                  ))}
              </section>

              {/* Datasets & Inputs */}
              <div className="h-px w-full bg-[#e5e7eb]" />
              <section
                ref={(el) => {
                  sectionRefs.current.datasets = el;
                }}
                className="flex flex-col gap-[4px] py-[10px]"
              >
                <button
                  type="button"
                  aria-expanded={!collapsed.datasets}
                  onClick={() => toggleSection("datasets")}
                  className="flex w-full items-center justify-between text-left"
                >
                  <h3 className="text-[14px] font-semibold leading-[20px] text-[#111827]">
                    Datasets &amp; Inputs
                  </h3>
                  {collapsed.datasets ? (
                    <ChevronRight
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  ) : (
                    <ChevronDown
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  )}
                </button>
                {!collapsed.datasets &&
                  (dna.datasets_or_inputs.length > 0 ? (
                    dna.datasets_or_inputs.length === 1 ? (
                      <p className="text-[13px] font-normal leading-[18px] text-[#4b5563]">
                        {dna.datasets_or_inputs[0]}
                      </p>
                    ) : (
                      <ul className="list-disc space-y-0.5 pl-4 text-[13px] font-normal leading-[18px] text-[#4b5563]">
                        {dna.datasets_or_inputs.map((ds, idx) => (
                          <li key={idx}>{ds}</li>
                        ))}
                      </ul>
                    )
                  ) : (
                    <p className="text-[12px] text-[#9ca3af]">None detected</p>
                  ))}
              </section>

              {/* Architecture Summary */}
              <div className="h-px w-full bg-[#e5e7eb]" />
              <section
                ref={(el) => {
                  sectionRefs.current.architecture = el;
                }}
                className="flex flex-col gap-[4px] py-[10px]"
              >
                <button
                  type="button"
                  aria-expanded={!collapsed.architecture}
                  onClick={() => toggleSection("architecture")}
                  className="flex w-full items-center justify-between text-left"
                >
                  <h3 className="text-[14px] font-semibold leading-[20px] text-[#111827]">
                    Architecture Summary
                  </h3>
                  {collapsed.architecture ? (
                    <ChevronRight
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  ) : (
                    <ChevronDown
                      aria-hidden="true"
                      className="h-4 w-4 text-[#9ca3af]"
                    />
                  )}
                </button>
                {!collapsed.architecture && (
                  <p className="text-[13px] font-normal leading-[18px] text-[#4b5563]">
                    {dna.architecture_summary}
                  </p>
                )}
              </section>

              {/* Provenance Footer */}
              <details className="mt-3 rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] px-[12px] py-[10px] text-[12px] text-[#4b5563]">
                <summary className="cursor-pointer font-semibold text-[#111827]">
                  Extraction Provenance &amp; Parser Diagnostics
                </summary>
                <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-2">
                  <div>
                    <span className="font-medium text-[#111827]">Provider:</span>{" "}
                    {dna.extraction_metadata.extractor_provider} (
                    {dna.extraction_metadata.extractor_model})
                  </div>
                  <div>
                    <span className="font-medium text-[#111827]">
                      Schema Version:
                    </span>{" "}
                    {dna.extraction_metadata.schema_version}
                  </div>
                  <div>
                    <span className="font-medium text-[#111827]">
                      Detected Sections:
                    </span>{" "}
                    {dna.extraction_metadata.detected_sections.join(", ") ||
                      "none"}
                  </div>
                  <div>
                    <span className="font-medium text-[#111827]">
                      Skipped Boilerplate Pages:
                    </span>{" "}
                    {skippedPages.length > 0 ? skippedPages.join(", ") : "none"}
                  </div>
                </div>
              </details>
            </div>
          )}
        </div>
      </div>
    </article>
  );
}
