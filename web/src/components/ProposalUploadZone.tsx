import React, { useEffect, useRef, useState } from "react";
import { AlertCircle, CheckCircle2, Clock, Loader2, Lock } from "lucide-react";
import fileIcon from "../assets/figma/file.svg";
import shieldVerifiedIcon from "../assets/figma/shield-verified.svg";
import uploadIcon from "../assets/figma/upload.svg";

interface LatestUploadedFile {
  filename: string;
  sha256Hash: string;
}

export interface UploadGateState {
  isLocked: boolean;
  teamCreated: boolean;
  supervisorAssigned: boolean;
  supervisorGateBypassed?: boolean;
  cohortLabel?: string;
  statusLabel?: string;
}

interface ProposalUploadZoneProps {
  isUploading: boolean;
  onUpload: (file: File) => Promise<void>;
  maxSizeMb?: number;
  latestFile?: LatestUploadedFile | null;
  uploadGate?: UploadGateState | null;
  registerTrigger?: (trigger: () => void) => void;
}

const ALLOWED_EXTENSIONS = [".pdf", ".docx"];

export function ProposalUploadZone({
  isUploading,
  onUpload,
  maxSizeMb = 50,
  latestFile = null,
  uploadGate = null,
  registerTrigger,
}: ProposalUploadZoneProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const isLocked = Boolean(uploadGate?.isLocked);

  useEffect(() => {
    if (!registerTrigger) return;
    registerTrigger(() => {
      if (!isUploading && !isLocked) {
        fileInputRef.current?.click();
      }
    });
  }, [registerTrigger, isUploading, isLocked]);

  const validateAndSubmit = async (file: File | undefined) => {
    setValidationError(null);
    if (!file || isLocked) return;

    const lower = file.name.toLowerCase();
    const validExt = ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext));
    if (!validExt) {
      setValidationError(
        `Unsupported file "${file.name}". Please upload a PDF or DOCX proposal.`
      );
      return;
    }

    if (file.size === 0) {
      setValidationError("Selected file is empty.");
      return;
    }

    if (file.size > maxSizeMb * 1024 * 1024) {
      setValidationError(`File exceeds the ${maxSizeMb} MB limit.`);
      return;
    }

    await onUpload(file);
  };

  const handleDrop = async (event: React.DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    setIsDragging(false);
    if (isUploading || isLocked) return;
    await validateAndSubmit(event.dataTransfer.files?.[0]);
  };

  const handleFileChange = async (
    event: React.ChangeEvent<HTMLInputElement>
  ) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    await validateAndSubmit(file);
  };

  if (isLocked && uploadGate) {
    return (
      <section aria-label="Proposal ingestion" className="flex w-full flex-col gap-[14px]">
        <div className="flex flex-col gap-[4px]">
          <h2 className="text-[21px] font-semibold leading-[28px] tracking-[-0.02em] text-[#111827]">
            Proposal ingestion
          </h2>
          <p className="text-[13px] font-normal leading-[20px] text-[#4b5563]">
            Upload your team&apos;s proposal once a supervisor is assigned.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-[8px] text-[11px]">
          <span className="rounded-[4px] bg-[#fffbeb] px-[7px] py-[2px] font-semibold text-[#92400e]">
            {uploadGate.statusLabel ?? "Awaiting supervisor"}
          </span>
          {uploadGate.cohortLabel && (
            <span className="text-[#4b5563]">Cohort · {uploadGate.cohortLabel}</span>
          )}
          <span className="text-[#4b5563]">Supervisor: Not assigned</span>
        </div>

        <div
          aria-disabled="true"
          data-testid="upload-locked-box"
          className="flex w-full flex-col items-center gap-[8px] rounded-[8px] border border-dashed border-[#d1d5db] bg-[#fafafa] px-[12px] py-[18px] text-center"
        >
          <div className="flex h-[36px] w-[36px] items-center justify-center rounded-[8px] bg-[#f3f4f6] text-[#4b5563]">
            <Lock aria-hidden="true" strokeWidth={1.5} className="h-[18px] w-[18px]" />
          </div>
          <p className="text-[13px] font-semibold leading-[20px] text-[#111827]">
            Upload locked
          </p>
          <p className="text-[12px] font-medium leading-[16px] text-[#4b5563]">
            PDF or DOCX · Max {maxSizeMb} MB
          </p>
        </div>

        {/* 3-Step Readiness Checklist (Figma 106:1537) */}
        <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[12px]">
          <p className="text-[11px] font-semibold uppercase tracking-[0.06em] text-[#4b5563]">
            Before you can upload
          </p>
          <ul className="mt-[8px] space-y-[8px] text-[12px]">
            <li className="flex items-center justify-between gap-[8px]">
              <span className="flex items-center gap-[6px] text-[#111827]">
                {uploadGate.teamCreated ? (
                  <CheckCircle2 strokeWidth={1.5} className="h-[14px] w-[14px] text-[#065f46]" />
                ) : (
                  <Clock strokeWidth={1.5} className="h-[14px] w-[14px] text-[#92400e]" />
                )}
                <span>Team created</span>
              </span>
              <span
                className={`text-[11px] font-semibold ${
                  uploadGate.teamCreated ? "text-[#065f46]" : "text-[#92400e]"
                }`}
              >
                {uploadGate.teamCreated ? "Done" : "Pending"}
              </span>
            </li>

            <li className="flex items-center justify-between gap-[8px]">
              <span className="flex items-center gap-[6px] text-[#111827]">
                {uploadGate.supervisorAssigned ||
                uploadGate.supervisorGateBypassed ? (
                  <CheckCircle2
                    strokeWidth={1.5}
                    className="h-[14px] w-[14px] text-[#065f46]"
                  />
                ) : (
                  <Clock
                    strokeWidth={1.5}
                    className="h-[14px] w-[14px] text-[#92400e]"
                  />
                )}
                <span>Supervisor assigned by Convener/Admin</span>
              </span>
              <span
                className={`text-[11px] font-semibold ${
                  uploadGate.supervisorAssigned ||
                  uploadGate.supervisorGateBypassed
                    ? "text-[#065f46]"
                    : "text-[#92400e]"
                }`}
              >
                {uploadGate.supervisorAssigned
                  ? "Done"
                  : uploadGate.supervisorGateBypassed
                    ? "Bypassed (test mode)"
                    : "Pending"}
              </span>
            </li>

            <li className="flex items-center justify-between gap-[8px]">
              <span className="flex items-center gap-[6px] text-[#4b5563]">
                <Clock strokeWidth={1.5} className="h-[14px] w-[14px] text-[#9ca3af]" />
                <span>File ≤ {maxSizeMb} MB</span>
              </span>
              <span className="text-[11px] font-medium text-[#4b5563]">
                Not checked
              </span>
            </li>
          </ul>
        </div>
      </section>
    );
  }

  return (
    <section aria-label="Proposal ingestion" className="flex w-full flex-col gap-[16px]">
      <div className="flex flex-col gap-[4px]">
        <h2 className="text-[21px] font-semibold leading-[28px] tracking-[-0.02em] text-[#111827]">
          Proposal ingestion
        </h2>
        <p className="text-[13px] font-normal leading-[20px] text-[#4b5563]">
          Upload FYP proposals and track DNA extraction.
        </p>
      </div>

      {uploadGate?.supervisorGateBypassed && (
        <div
          role="status"
          data-testid="supervisor-gate-bypass-notice"
          className="flex items-start gap-[8px] rounded-[6px] border border-[#fde68a] bg-[#fffbeb] px-[12px] py-[8px] text-[12px] leading-[18px] text-[#92400e]"
        >
          <Clock
            aria-hidden="true"
            strokeWidth={1.5}
            className="mt-[2px] h-[14px] w-[14px] shrink-0"
          />
          <span>
            <strong className="font-semibold">
              Test mode: supervisor gate bypassed.
            </strong>{" "}
            Your team does not have a supervisor assigned yet, but uploads are
            temporarily unlocked for end-to-end testing.
          </span>
        </div>
      )}

      <div className="flex w-full flex-col gap-[8px]">
        <div
          role="button"
          tabIndex={0}
          aria-label="Upload proposal file"
          aria-busy={isUploading}
          onClick={() => !isUploading && fileInputRef.current?.click()}
          onKeyDown={(e) => {
            if ((e.key === "Enter" || e.key === " ") && !isUploading) {
              if (e.key === " ") {
                e.preventDefault();
              }
              fileInputRef.current?.click();
            }
          }}
          onDragOver={(e) => {
            e.preventDefault();
            if (!isUploading) setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          className={`flex w-full cursor-pointer flex-col items-center gap-[8px] rounded-[8px] border border-dashed px-[12px] py-[16px] text-center transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2563eb] focus-visible:ring-offset-1 ${
            isDragging
              ? "border-[#0f766e] bg-[#f0fdfa]"
              : "border-[#c7cdd6] bg-white hover:border-[#0f766e] hover:bg-[#fafafa]"
          } ${isUploading ? "pointer-events-none opacity-70" : ""}`}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".pdf,.docx"
            onChange={handleFileChange}
            data-testid="proposal-file-input"
            className="hidden"
          />

          {isUploading ? (
            <>
              <div className="flex h-[36px] w-[36px] shrink-0 items-center justify-center rounded-[8px] bg-[#f3f4f6]">
                <Loader2
                  aria-hidden="true"
                  className="h-[18px] w-[18px] animate-spin text-[#0f766e]"
                />
              </div>
              <div className="flex flex-col items-center gap-[2px]">
                <p className="text-[13px] font-semibold leading-[20px] text-[#111827]">
                  Parsing &amp; Extracting Proposal DNA...
                </p>
                <p className="text-[12px] font-medium leading-[16px] text-[#4b5563]">
                  Uploading to tenant storage and analyzing document structure
                </p>
              </div>
            </>
          ) : (
            <>
              <div className="flex h-[36px] w-[36px] shrink-0 items-center justify-center rounded-[8px] bg-[#f3f4f6]">
                <img
                  src={uploadIcon}
                  alt=""
                  aria-hidden="true"
                  className="h-[18px] w-[18px] shrink-0"
                />
              </div>
              <div className="flex flex-col items-center gap-[2px] text-[#111827]">
                <p className="text-[13px] font-semibold leading-[20px]">
                  Drop PDF or DOCX proposal · Max {maxSizeMb}MB
                </p>
                <p className="text-[12px] font-medium leading-[16px]">
                  or browse files
                </p>
              </div>
            </>
          )}
        </div>

        {latestFile && (
          <div className="flex w-full items-center gap-[8px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] py-[8px]">
            <img
              src={fileIcon}
              alt=""
              aria-hidden="true"
              className="h-[15px] w-[15px] shrink-0"
            />
            <span
              title={latestFile.filename}
              className="min-w-0 flex-1 truncate text-[12px] font-medium leading-[16px] text-[#111827]"
            >
              {latestFile.filename}
            </span>
            <span
              title={`SHA-256: ${latestFile.sha256Hash}`}
              className="inline-flex shrink-0 items-center gap-[4px] whitespace-nowrap rounded-[4px] bg-[#ecfdf5] px-[6px] py-[2px] text-[11px] font-medium leading-[16px] text-[#065f46]"
            >
              <img
                src={shieldVerifiedIcon}
                alt=""
                aria-hidden="true"
                className="h-[13px] w-[13px] shrink-0"
              />
              <span>SHA-256 verified</span>
            </span>
          </div>
        )}

        {validationError && (
          <div
            role="alert"
            className="flex items-start gap-[8px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[10px] py-[8px] text-[12px] leading-[16px] text-[#991b1b]"
          >
            <AlertCircle
              aria-hidden="true"
              className="mt-0.5 h-[14px] w-[14px] shrink-0"
            />
            <span>{validationError}</span>
          </div>
        )}
      </div>
    </section>
  );
}
