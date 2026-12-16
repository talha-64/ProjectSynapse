import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Database,
  FileCode2,
  Fingerprint,
  Layers,
  User,
  Users,
  XCircle,
} from "lucide-react";
import type { ProposalDetail } from "../types/proposal";

interface ProposalDNAViewerProps {
  proposal: ProposalDetail | null;
}

export function ProposalDNAViewer({ proposal }: ProposalDNAViewerProps) {
  if (!proposal) {
    return (
      <div className="flex h-full min-h-[420px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white/70 p-10 text-center">
        <Layers className="mb-3 h-10 w-10 text-slate-300" />
        <h3 className="text-base font-semibold text-slate-700">
          No Proposal Selected
        </h3>
        <p className="mt-1 max-w-sm text-sm text-slate-500">
          Upload a PDF or DOCX proposal on the left, or select an existing
          record to inspect its extracted Proposal DNA.
        </p>
      </div>
    );
  }

  const dna = proposal.dna;

  return (
    <div className="space-y-5">
      {/* Top Summary Banner */}
      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              {dna?.domain && (
                <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-medium text-indigo-700">
                  {dna.domain}
                </span>
              )}
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                  proposal.status === "DNA_EXTRACTED"
                    ? "bg-emerald-50 text-emerald-700"
                    : proposal.status === "FAILED"
                      ? "bg-red-50 text-red-700"
                      : "bg-amber-50 text-amber-700"
                }`}
              >
                {proposal.status === "DNA_EXTRACTED" ? (
                  <CheckCircle2 className="h-3.5 w-3.5" />
                ) : (
                  <XCircle className="h-3.5 w-3.5" />
                )}
                {proposal.status}
              </span>
            </div>
            <h1 className="mt-2 text-xl font-bold text-slate-900">
              {dna?.title || proposal.original_filename}
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              File: <span className="font-medium">{proposal.original_filename}</span>
              {proposal.page_count ? ` · ${proposal.page_count} pages` : ""}
              {" · "}
              {(proposal.file_size_bytes / 1024).toFixed(1)} KB
            </p>
          </div>

          <div className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 font-mono text-xs text-slate-600">
            <Fingerprint className="h-3.5 w-3.5 text-slate-400" />
            <span title={proposal.sha256_hash}>
              SHA-256: {proposal.sha256_hash.slice(0, 12)}...
            </span>
          </div>
        </div>

        {/* Academic Metadata Row */}
        {dna && (
          <div className="mt-4 grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 sm:grid-cols-3">
            <div className="flex items-start gap-2">
              <Users className="mt-0.5 h-4 w-4 text-slate-400" />
              <div>
                <p className="text-[11px] font-semibold uppercase text-slate-500">
                  Authors
                </p>
                {dna.authors.length > 0 ? (
                  <ul className="mt-0.5 space-y-0.5 text-xs text-slate-800">
                    {dna.authors.map((author, idx) => (
                      <li key={`${author.name}-${idx}`}>
                        {author.name}
                        {author.identifier && (
                          <span className="ml-1 font-mono text-slate-500">
                            ({author.identifier})
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-slate-400">Not detected</p>
                )}
              </div>
            </div>

            <div className="flex items-start gap-2">
              <User className="mt-0.5 h-4 w-4 text-slate-400" />
              <div>
                <p className="text-[11px] font-semibold uppercase text-slate-500">
                  Supervisor
                </p>
                <p className="mt-0.5 text-xs text-slate-800">
                  {dna.supervisor || (
                    <span className="text-slate-400">Not detected</span>
                  )}
                </p>
              </div>
            </div>

            <div className="flex items-start gap-2">
              <FileCode2 className="mt-0.5 h-4 w-4 text-slate-400" />
              <div>
                <p className="text-[11px] font-semibold uppercase text-slate-500">
                  Session / Term
                </p>
                <p className="mt-0.5 text-xs text-slate-800">
                  {dna.session_or_term || (
                    <span className="text-slate-400">Not specified</span>
                  )}
                </p>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Failure Alert */}
      {proposal.status === "FAILED" && (
        <div
          role="alert"
          className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-800"
        >
          <p className="font-semibold">Ingestion Failed</p>
          <p className="mt-1 text-xs">
            {proposal.error_message || "An unknown error occurred during parsing."}
          </p>
        </div>
      )}

      {/* Warnings */}
      {dna && dna.extraction_metadata.warnings.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-4">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase text-amber-800">
            <AlertTriangle className="h-4 w-4" />
            Extraction Notes &amp; Warnings
          </div>
          <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-amber-900">
            {dna.extraction_metadata.warnings.map((warning, idx) => (
              <li key={idx}>{warning}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Core DNA Cards */}
      {dna && (
        <>
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Problem Statement
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-800">
                {dna.problem_statement}
              </p>
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Proposed Solution
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-800">
                {dna.proposed_solution}
              </p>
            </section>
          </div>

          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Architecture Summary
            </h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-800">
              {dna.architecture_summary}
            </p>
          </section>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Research Questions
              </h3>
              {dna.research_questions.length > 0 ? (
                <ol className="mt-2 list-decimal space-y-1.5 pl-5 text-sm text-slate-800">
                  {dna.research_questions.map((rq, idx) => (
                    <li key={idx}>{rq}</li>
                  ))}
                </ol>
              ) : (
                <p className="mt-2 text-xs text-slate-400">None detected</p>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Objectives
              </h3>
              {dna.objectives.length > 0 ? (
                <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-slate-800">
                  {dna.objectives.map((obj, idx) => (
                    <li key={idx}>{obj}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-xs text-slate-400">None detected</p>
              )}
            </section>
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center gap-1.5">
                <Cpu className="h-4 w-4 text-indigo-500" />
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Tech Stack
                </h3>
              </div>
              {dna.tech_stack.length > 0 ? (
                <div className="mt-3 flex flex-wrap gap-2">
                  {dna.tech_stack.map((tech) => (
                    <span
                      key={tech}
                      className="rounded-md border border-indigo-100 bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-800"
                    >
                      {tech}
                    </span>
                  ))}
                </div>
              ) : (
                <p className="mt-2 text-xs text-slate-400">None detected</p>
              )}
            </section>

            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex items-center gap-1.5">
                <Database className="h-4 w-4 text-emerald-600" />
                <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Datasets &amp; Inputs
                </h3>
              </div>
              {dna.datasets_or_inputs.length > 0 ? (
                <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-slate-800">
                  {dna.datasets_or_inputs.map((ds, idx) => (
                    <li key={idx}>{ds}</li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-xs text-slate-400">None detected</p>
              )}
            </section>
          </div>

          {dna.key_features.length > 0 && (
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Key Features &amp; Deliverables
              </h3>
              <ul className="mt-2 list-disc space-y-1.5 pl-5 text-sm text-slate-800">
                {dna.key_features.map((feat, idx) => (
                  <li key={idx}>{feat}</li>
                ))}
              </ul>
            </section>
          )}

          {/* Provenance Footer */}
          <details className="rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs text-slate-600">
            <summary className="cursor-pointer font-semibold text-slate-700">
              Extraction Provenance &amp; Parser Diagnostics
            </summary>
            <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2">
              <div>
                <span className="font-medium text-slate-700">Provider:</span>{" "}
                {dna.extraction_metadata.extractor_provider} (
                {dna.extraction_metadata.extractor_model})
              </div>
              <div>
                <span className="font-medium text-slate-700">Schema Version:</span>{" "}
                {dna.extraction_metadata.schema_version}
              </div>
              <div>
                <span className="font-medium text-slate-700">Detected Sections:</span>{" "}
                {dna.extraction_metadata.detected_sections.join(", ") || "none"}
              </div>
              <div>
                <span className="font-medium text-slate-700">Skipped Boilerplate Pages:</span>{" "}
                {dna.extraction_metadata.skipped_boilerplate_pages.length > 0
                  ? dna.extraction_metadata.skipped_boilerplate_pages.join(", ")
                  : "none"}
              </div>
            </div>
          </details>
        </>
      )}
    </div>
  );
}
