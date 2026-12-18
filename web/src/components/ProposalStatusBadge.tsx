import checkIcon from "../assets/figma/check.svg";
import clockParsingIcon from "../assets/figma/clock-parsing.svg";
import warnIcon from "../assets/figma/warn.svg";
import type { ProposalStatus } from "../types/proposal";

interface ProposalStatusBadgeProps {
  status: ProposalStatus;
}

const STATUS_META: Record<
  ProposalStatus,
  { label: string; icon: string; containerClass: string }
> = {
  DNA_EXTRACTED: {
    label: "DNA Extracted",
    icon: checkIcon,
    containerClass: "bg-[#ecfdf5] text-[#065f46]",
  },
  PARSING: {
    label: "Parsing",
    icon: clockParsingIcon,
    containerClass: "bg-[#f3f4f6] text-[#4b5563]",
  },
  UPLOADED: {
    label: "Uploaded",
    icon: clockParsingIcon,
    containerClass: "bg-[#f3f4f6] text-[#4b5563]",
  },
  FAILED: {
    label: "Failed",
    icon: warnIcon,
    containerClass: "bg-[#fffbeb] text-[#92400e]",
  },
};

export function ProposalStatusBadge({ status }: ProposalStatusBadgeProps) {
  const meta = STATUS_META[status];

  return (
    <span
      className={`inline-flex shrink-0 items-center gap-[4px] whitespace-nowrap rounded-[4px] px-[7px] py-[3px] text-[11px] font-medium leading-[16px] ${meta.containerClass}`}
    >
      <img
        src={meta.icon}
        alt=""
        aria-hidden="true"
        className="h-[12px] w-[12px] shrink-0"
      />
      <span>{meta.label}</span>
    </span>
  );
}
