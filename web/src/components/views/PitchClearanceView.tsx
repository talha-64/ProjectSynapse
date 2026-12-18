import { useState } from "react";
import infoTealIcon from "../../assets/figma/info-teal.svg";
import shieldVerifiedIcon from "../../assets/figma/shield-verified.svg";
import type { ProposalDetail } from "../../types/proposal";

interface PitchClearanceViewProps {
  selectedProposal: ProposalDetail | null;
}

export function PitchClearanceView({
  selectedProposal,
}: PitchClearanceViewProps) {
  const [isLocked, setIsLocked] = useState(true);

  const proposalTitle =
    selectedProposal?.dna?.title ||
    selectedProposal?.original_filename ||
    "FYP-2026-014 · Project Synapse";
  const certHash =
    selectedProposal?.sha256_hash ||
    "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08";

  return (
    <section
      aria-label="Pitch & IP Clearance"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto overscroll-contain bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1040px] flex-col gap-[20px]">
        <div className="flex flex-col gap-[6px]">
          <p className="text-[12px] font-semibold leading-[20px] text-[#0f766e]">
            Pitch Reservation &amp; QR Clearance
          </p>
          <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827] lg:text-[28px]">
            Pitch &amp; IP Clearance
          </h1>
          <p className="text-[13px] text-[#4b5563]">
            Manage temporary topic reservations, SHA-256 QR clearance
            certificates, and IP continuation handshakes.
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
              Slice 4 Preview · Pending Backend Wiring:
            </strong>{" "}
            Reservation lock timer and QR clearance PDF generation are previewed
            with local state until Feature Slice 4 endpoints are connected.
          </span>
        </div>

        <div className="grid grid-cols-1 gap-[16px] lg:grid-cols-2">
          {/* Reservation Lock Status Card */}
          <div className="flex flex-col justify-between gap-[16px] rounded-[8px] border border-[#e5e7eb] bg-white p-[20px]">
            <div className="flex flex-col gap-[10px]">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[15px] font-semibold text-[#111827]">
                  Reservation Lock Status
                </h2>
                <span
                  className={`inline-flex rounded-[4px] px-[8px] py-[2px] text-[11px] font-semibold ${
                    isLocked
                      ? "bg-[#ecfdf5] text-[#065f46]"
                      : "bg-[#f3f4f6] text-[#4b5563]"
                  }`}
                >
                  {isLocked ? "Slot Reserved" : "Unlocked"}
                </span>
              </div>
              <p className="text-[13px] font-medium text-[#111827]">
                {proposalTitle}
              </p>
              <div className="grid grid-cols-2 gap-[10px] rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[12px] text-[12px]">
                <div>
                  <p className="text-[11px] text-[#4b5563]">Expiry Window</p>
                  <p className="mt-0.5 font-semibold text-[#111827]">
                    {isLocked ? "13d 18h 42m remaining" : "No active lock"}
                  </p>
                </div>
                <div>
                  <p className="text-[11px] text-[#4b5563]">Clearance Scope</p>
                  <p className="mt-0.5 font-semibold text-[#111827]">
                    Tenant-Exclusive Pitch
                  </p>
                </div>
              </div>
            </div>

            <button
              type="button"
              onClick={() => setIsLocked((prev) => !prev)}
              className="inline-flex h-[34px] items-center justify-center rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] px-[12px] text-[12px] font-semibold text-[#111827] transition hover:bg-[#f3f4f6]"
            >
              {isLocked ? "Release Reservation Preview" : "Reserve Pitch Slot"}
            </button>
          </div>

          {/* QR Clearance Certificate Card */}
          <div className="flex flex-col justify-between gap-[16px] rounded-[8px] border border-[#e5e7eb] bg-white p-[20px]">
            <div className="flex flex-col gap-[10px]">
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-[15px] font-semibold text-[#111827]">
                  QR Clearance Certificate
                </h2>
                <span className="inline-flex items-center gap-[4px] rounded-[4px] bg-[#ecfdf5] px-[8px] py-[2px] text-[11px] font-semibold text-[#065f46]">
                  <img
                    src={shieldVerifiedIcon}
                    alt=""
                    aria-hidden="true"
                    className="h-[13px] w-[13px]"
                  />
                  <span>SHA-256 Signed</span>
                </span>
              </div>

              <div className="flex items-center gap-[16px] rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[14px]">
                <div
                  aria-label="QR code preview placeholder"
                  className="grid h-[76px] w-[76px] shrink-0 grid-cols-4 gap-[3px] rounded-[6px] border border-[#e5e7eb] bg-white p-[8px]"
                >
                  {Array.from({ length: 16 }).map((_, idx) => (
                    <span
                      key={idx}
                      className={`rounded-[1px] ${
                        idx % 3 === 0 || idx === 5 || idx === 10
                          ? "bg-[#111827]"
                          : "bg-[#e5e7eb]"
                      }`}
                    />
                  ))}
                </div>
                <div className="min-w-0 flex-1 text-[12px]">
                  <p className="font-semibold text-[#111827]">
                    Certificate Fingerprint
                  </p>
                  <p
                    title={certHash}
                    className="mt-0.5 truncate font-mono text-[11px] text-[#4b5563]"
                  >
                    {certHash}
                  </p>
                  <p className="mt-1 text-[11px] text-[#4b5563]">
                    Scannable via Expo Mobile Clearance Scanner
                  </p>
                </div>
              </div>
            </div>

            <div className="text-[11px] text-[#4b5563]">
              IP Continuation Handshake: Signed URL transfer triggers after
              supervisor approval.
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
