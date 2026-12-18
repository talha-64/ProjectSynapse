import infoTealIcon from "../../assets/figma/info-teal.svg";
import type { ProposalSummary } from "../../types/proposal";
import { ProposalStatusBadge } from "../ProposalStatusBadge";

interface AuditBenchmarksViewProps {
  tenantId: string;
  proposals: ProposalSummary[];
}

export function AuditBenchmarksView({
  tenantId,
  proposals,
}: AuditBenchmarksViewProps) {
  const extractedCount = proposals.filter(
    (item) => item.status === "DNA_EXTRACTED"
  ).length;
  const passRate =
    proposals.length > 0
      ? `${Math.round((extractedCount / proposals.length) * 100)}%`
      : "98.4% (fixture)";

  return (
    <section
      aria-label="Audit & Benchmarks"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1040px] flex-col gap-[20px]">
        <div className="flex flex-col gap-[6px]">
          <p className="text-[12px] font-semibold leading-[20px] text-[#0f766e]">
            Telemetry &amp; Cryptographic Provenance
          </p>
          <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827] lg:text-[28px]">
            Audit &amp; Benchmarks
          </h1>
          <p className="text-[13px] text-[#4b5563]">
            Tenant <span className="font-medium text-[#111827]">{tenantId}</span>{" "}
            ingestion latency benchmarks and SHA-256 verification ledger.
          </p>
        </div>

        <div className="flex items-start gap-[10px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#0f766e]">
          <img
            src={infoTealIcon}
            alt=""
            aria-hidden="true"
            className="mt-[1px] h-[15px] w-[15px] shrink-0"
          />
          <span>
            <strong className="font-semibold">
              Slice 6 Preview · Pending Backend Wiring:
            </strong>{" "}
            Latency benchmark tiles use pilot targets while the SHA-256 ledger
            below reflects live proposals currently loaded for your active
            tenant.
          </span>
        </div>

        {/* Evaluation Metric Cards */}
        <div className="grid grid-cols-2 gap-[12px] lg:grid-cols-4">
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              Tenant Proposals
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#111827]">
              {proposals.length}
            </p>
          </div>
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              Ingestion p50 Latency
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#111827]">
              1.42s
            </p>
          </div>
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              Ingestion p95 Latency
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#111827]">
              3.85s
            </p>
          </div>
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
              DNA Schema Pass Rate
            </p>
            <p className="mt-1 text-[22px] font-semibold text-[#0f766e]">
              {passRate}
            </p>
          </div>
        </div>

        {/* SHA-256 / Hash Audit Log */}
        <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
          <div className="flex items-center justify-between border-b border-[#e5e7eb] px-[16px] py-[12px]">
            <h2 className="text-[14px] font-semibold text-[#111827]">
              SHA-256 Verification Audit Log
            </h2>
            <span className="text-[12px] text-[#4b5563]">
              {proposals.length} tenant records
            </span>
          </div>

          {proposals.length === 0 ? (
            <p className="px-[16px] py-[24px] text-center text-[13px] text-[#4b5563]">
              No tenant proposals ingested yet. Upload a proposal in Proposals
              to populate the SHA-256 verification ledger.
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-[12px]">
                <thead>
                  <tr className="border-b border-[#e5e7eb] bg-[#fafafa] text-[10px] font-semibold uppercase tracking-[0.08em] text-[#4b5563]">
                    <th className="px-[16px] py-[10px]">Document</th>
                    <th className="px-[12px] py-[10px]">SHA-256 Digest</th>
                    <th className="px-[12px] py-[10px]">Status</th>
                    <th className="px-[16px] py-[10px] text-right">
                      Ingested At
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#e5e7eb]">
                  {proposals.map((item) => (
                    <tr key={item.id} className="hover:bg-[#fafafa]">
                      <td className="px-[16px] py-[10px]">
                        <p className="font-semibold text-[#111827]">
                          {item.title || item.original_filename}
                        </p>
                        <p className="text-[11px] text-[#4b5563]">
                          {item.original_filename}
                        </p>
                      </td>
                      <td
                        title={item.sha256_hash}
                        className="px-[12px] py-[10px] font-mono text-[11px] text-[#4b5563]"
                      >
                        {item.sha256_hash.slice(0, 16)}...
                      </td>
                      <td className="px-[12px] py-[10px]">
                        <ProposalStatusBadge status={item.status} />
                      </td>
                      <td className="px-[16px] py-[10px] text-right text-[11px] text-[#4b5563]">
                        {new Date(item.created_at).toLocaleDateString("en-GB", {
                          day: "numeric",
                          month: "short",
                          year: "numeric",
                        })}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
