import clockMutedIcon from "../assets/figma/clock-muted.svg";
import type { ProposalSummary } from "../types/proposal";
import { ProposalStatusBadge } from "./ProposalStatusBadge";

export interface ProposalListSidebarProps {
  proposals: ProposalSummary[];
  selectedId: string | null;
  isLoading: boolean;
  onSelect: (proposalId: string) => void;
}

function formatSubmissionDate(isoDate: string): string {
  const parsed = new Date(isoDate);
  if (Number.isNaN(parsed.getTime())) {
    return isoDate;
  }
  return parsed.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

export function ProposalListSidebar({
  proposals,
  selectedId,
  isLoading,
  onSelect,
}: ProposalListSidebarProps) {
  const countLabel =
    proposals.length === 1
      ? "1 submission"
      : `${proposals.length} submissions`;

  return (
    <section
      aria-label="Recent submissions"
      className="flex min-h-0 w-full flex-1 flex-col overflow-hidden"
    >
      {/* Anchored Header */}
      <div className="shrink-0">
        <div className="flex items-center justify-between pb-[12px]">
          <h2 className="text-[16px] font-semibold leading-[24px] text-[#111827]">
            Recent submissions
          </h2>
          <span className="text-[12px] font-normal leading-[16px] text-[#4b5563]">
            {countLabel}
          </span>
        </div>

        <div className="h-px w-full bg-[#e5e7eb]" />

        <div className="flex w-full items-center gap-[8px] px-[10px] py-[8px] text-[10px] font-semibold uppercase leading-[16px] tracking-[0.08em] text-[#4b5563]">
          <span className="min-w-0 flex-1">PROPOSAL / STUDENT LEAD</span>
          <span className="shrink-0 whitespace-nowrap">STATUS</span>
        </div>

        <div className="h-px w-full bg-[#e5e7eb]" />
      </div>

      {/* Independently Scrollable List (all rows rendered without truncation) */}
      <div
        data-testid="proposal-list-scroll"
        className="min-h-0 flex-1 overflow-y-auto overscroll-contain"
      >
        {isLoading ? (
          <p className="py-[24px] text-center text-[12px] text-[#4b5563]">
            Loading proposals...
          </p>
        ) : proposals.length === 0 ? (
          <p className="py-[24px] text-center text-[12px] text-[#4b5563]">
            No proposals ingested for this tenant yet.
          </p>
        ) : (
          <ul className="divide-y divide-[#e5e7eb]">
            {proposals.map((item) => {
              const active = item.id === selectedId;
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    aria-current={active ? "true" : undefined}
                    onClick={() => onSelect(item.id)}
                    className={`relative flex w-full items-center gap-[8px] px-[10px] py-[9px] text-left transition ${
                      active ? "bg-[#f0fdfa]" : "bg-white hover:bg-[#fafafa]"
                    }`}
                  >
                    {active && (
                      <span
                        aria-hidden="true"
                        className="absolute bottom-0 left-0 top-0 w-[2px] bg-[#0f766e]"
                      />
                    )}
                    <div className="flex min-w-0 flex-1 flex-col gap-[2px]">
                      <span
                        className={`truncate text-[13px] font-semibold leading-[20px] ${
                          active ? "text-[#0f766e]" : "text-[#111827]"
                        }`}
                      >
                        {item.title || item.original_filename}
                      </span>
                      <span className="truncate text-[11px] font-normal leading-[16px] text-[#4b5563]">
                        {[
                          item.uploaded_by_name
                            ? `Uploaded by ${item.uploaded_by_name}`
                            : item.uploaded_by,
                          item.team_name,
                          formatSubmissionDate(item.created_at),
                        ]
                          .filter(Boolean)
                          .join(" · ")}
                      </span>
                    </div>
                    <ProposalStatusBadge status={item.status} />
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {/* Anchored Footer */}
      <div className="flex shrink-0 items-center gap-[6px] border-t border-[#e5e7eb] pt-[10px]">
        <img
          src={clockMutedIcon}
          alt=""
          aria-hidden="true"
          className="h-[13px] w-[13px] shrink-0"
        />
        <span className="text-[11px] font-normal leading-[16px] text-[#4b5563]">
          Sorted by most recent submission
        </span>
      </div>
    </section>
  );
}
