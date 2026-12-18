import type { ProposalDetail } from "../../types/proposal";

interface SettingsViewProps {
  tenantId: string;
  onTenantChange: (tenantId: string) => void;
  selectedProposal: ProposalDetail | null;
}

export function SettingsView({
  tenantId,
  onTenantChange,
  selectedProposal,
}: SettingsViewProps) {
  const extractionMeta = selectedProposal?.dna?.extraction_metadata;

  return (
    <section
      aria-label="Settings"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[840px] flex-col gap-[20px]">
        <div className="flex flex-col gap-[6px]">
          <p className="text-[12px] font-semibold leading-[20px] text-[#0f766e]">
            Workspace Configuration
          </p>
          <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827] lg:text-[28px]">
            Settings
          </h1>
          <p className="text-[13px] text-[#4b5563]">
            Configure active tenant isolation (`X-Tenant-ID`), review upload
            constraints, and inspect extractor runtime metadata.
          </p>
        </div>

        {/* Tenant / Workspace Defaults */}
        <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[20px]">
          <h2 className="text-[15px] font-semibold text-[#111827]">
            Tenant &amp; Workspace Defaults
          </h2>
          <p className="mt-1 text-[12px] text-[#4b5563]">
            Changes immediately synchronize with the sidebar Workspace selector
            and scope all API requests via the{" "}
            <code className="font-mono text-[#111827]">X-Tenant-ID</code>{" "}
            header.
          </p>

          <div className="mt-4 max-w-md">
            <label
              htmlFor="settings-tenant-input"
              className="block text-[12px] font-semibold text-[#111827]"
            >
              Active Tenant Identifier (X-Tenant-ID)
            </label>
            <input
              id="settings-tenant-input"
              type="text"
              value={tenantId}
              onChange={(e) => onTenantChange(e.target.value)}
              className="mt-1.5 w-full rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] px-[12px] py-[8px] text-[13px] font-medium text-[#111827] focus:border-[#0f766e] focus:bg-white focus:outline-none"
            />
          </div>
        </div>

        {/* Upload Policy & Extractor Readouts */}
        <div className="grid grid-cols-1 gap-[16px] sm:grid-cols-2">
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Upload Constraints
            </h2>
            <dl className="mt-3 space-y-2 text-[12px]">
              <div className="flex justify-between gap-2">
                <dt className="text-[#4b5563]">Allowed Formats</dt>
                <dd className="font-semibold text-[#111827]">PDF, DOCX</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[#4b5563]">Client Max File Size</dt>
                <dd className="font-semibold text-[#111827]">20 MB</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[#4b5563]">Integrity Hashing</dt>
                <dd className="font-semibold text-[#065f46]">SHA-256 Active</dd>
              </div>
            </dl>
          </div>

          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Extractor Provider Status
            </h2>
            <dl className="mt-3 space-y-2 text-[12px]">
              <div className="flex justify-between gap-2">
                <dt className="text-[#4b5563]">Provider</dt>
                <dd className="font-semibold text-[#111827]">
                  {extractionMeta?.extractor_provider ?? "FastAPI / PyMuPDF"}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[#4b5563]">Model</dt>
                <dd className="truncate font-semibold text-[#111827]">
                  {extractionMeta?.extractor_model ?? "Configured on backend"}
                </dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[#4b5563]">DNA Schema Version</dt>
                <dd className="font-semibold text-[#111827]">
                  {extractionMeta?.schema_version ?? "1.0"}
                </dd>
              </div>
            </dl>
          </div>
        </div>
      </div>
    </section>
  );
}
