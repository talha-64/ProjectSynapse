import { FileText } from "lucide-react";
import type { ProposalStatus, ProposalSummary } from "../types/proposal";

interface ProposalListSidebarProps {
  proposals: ProposalSummary[];
  selectedId: string | null;
  isLoading: boolean;
  onSelect: (proposalId: string) => void;
}

const STATUS_STYLES: Record<ProposalStatus, string> = {
  UPLOADED: "bg-slate-100 text-slate-700 border-slate-200",
  PARSING: "bg-amber-50 text-amber-700 border-amber-200",
  DNA_EXTRACTED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  FAILED: "bg-red-50 text-red-700 border-red-200",
};

export function ProposalListSidebar({
  proposals,
  selectedId,
  isLoading,
  onSelect,
}: ProposalListSidebarProps) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700">
          Ingested Proposals
        </h2>
        <span className="rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
          {proposals.length}
        </span>
      </div>

      {isLoading ? (
        <p className="py-6 text-center text-xs text-slate-500">
          Loading proposals...
        </p>
      ) : proposals.length === 0 ? (
        <p className="py-6 text-center text-xs text-slate-500">
          No proposals ingested for this tenant yet.
        </p>
      ) : (
        <ul className="space-y-2">
          {proposals.map((item) => {
            const active = item.id === selectedId;
            return (
              <li key={item.id}>
                <button
                  type="button"
                  onClick={() => onSelect(item.id)}
                  className={`w-full rounded-lg border p-3 text-left transition ${
                    active
                      ? "border-indigo-500 bg-indigo-50/50 ring-1 ring-indigo-500"
                      : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex min-w-0 items-center gap-2">
                      <FileText className="h-4 w-4 shrink-0 text-slate-400" />
                      <span className="truncate text-sm font-medium text-slate-900">
                        {item.title || item.original_filename}
                      </span>
                    </div>
                    <span
                      className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${STATUS_STYLES[item.status]}`}
                    >
                      {item.status}
                    </span>
                  </div>
                  <div className="mt-1.5 flex items-center justify-between text-xs text-slate-500">
                    <span className="truncate">{item.original_filename}</span>
                    <span className="shrink-0">
                      {new Date(item.created_at).toLocaleDateString()}
                    </span>
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
