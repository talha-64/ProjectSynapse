import { ShieldAlert } from "lucide-react";
import { formatRoleLabel, type WorkspaceRole } from "../../types/auth";

interface Restricted403ViewProps {
  attemptedHash: string;
  activeRole: WorkspaceRole | null;
  onBackToHome: () => void;
  onViewPermissions: () => void;
}

export function Restricted403View({
  attemptedHash,
  activeRole,
  onBackToHome,
  onViewPermissions,
}: Restricted403ViewProps) {
  const roleDisplay = formatRoleLabel(activeRole);
  const roleCode = activeRole ?? "unknown";

  return (
    <section
      aria-label="403 Access Restricted"
      className="flex h-full min-h-0 w-full flex-col items-center justify-center bg-[#fafafa] px-[20px] py-[32px]"
    >
      <div className="flex w-full max-w-[520px] flex-col items-start gap-[16px] rounded-[8px] border border-[#e5e7eb] bg-white p-[28px]">
        <div className="flex h-[36px] w-[36px] items-center justify-center rounded-[8px] bg-[#fef2f2] text-[#991b1b]">
          <ShieldAlert aria-hidden="true" strokeWidth={1.5} className="h-[18px] w-[18px]" />
        </div>

        <div className="flex flex-col gap-[6px]">
          <h1 className="text-[22px] font-semibold leading-[28px] tracking-[-0.02em] text-[#111827]">
            403 · Access Restricted
          </h1>
          <p className="text-[13px] leading-[20px] text-[#4b5563]">
            Your current role ({roleDisplay}) does not have permission to view{" "}
            <code className="font-mono text-[#111827]">{attemptedHash}</code>.
            Contact your workspace administrator if you need access.
          </p>
        </div>

        <div className="w-full rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] px-[12px] py-[8px] font-mono text-[11px] text-[#4b5563]">
          Route: {attemptedHash} · Active Role: {roleCode}
        </div>

        <div className="flex flex-wrap items-center gap-[8px] pt-[4px]">
          <button
            type="button"
            onClick={onBackToHome}
            className="inline-flex h-[34px] items-center justify-center rounded-[6px] bg-[#2563eb] px-[14px] text-[12px] font-semibold text-white transition hover:bg-[#1d4ed8]"
          >
            Back to Home
          </button>
          <button
            type="button"
            onClick={onViewPermissions}
            className="inline-flex h-[34px] items-center justify-center rounded-[6px] border border-[#e5e7eb] bg-white px-[14px] text-[12px] font-semibold text-[#111827] transition hover:bg-[#fafafa]"
          >
            View My Permissions
          </button>
        </div>
      </div>
    </section>
  );
}
