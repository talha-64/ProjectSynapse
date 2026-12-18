import React, { useEffect, useRef, useState } from "react";
import { AlertCircle, Loader2 } from "lucide-react";
import fileIcon from "../assets/figma/file.svg";
import shieldVerifiedIcon from "../assets/figma/shield-verified.svg";
import uploadIcon from "../assets/figma/upload.svg";

interface LatestUploadedFile {
  filename: string;
  sha256Hash: string;
}

interface ProposalUploadZoneProps {
  isUploading: boolean;
  onUpload: (file: File) => Promise<void>;
  maxSizeMb?: number;
  latestFile?: LatestUploadedFile | null;
  registerTrigger?: (trigger: () => void) => void;
}

const ALLOWED_EXTENSIONS = [".pdf", ".docx"];

export function ProposalUploadZone({
  isUploading,
  onUpload,
  maxSizeMb = 20,
  latestFile = null,
  registerTrigger,
}: ProposalUploadZoneProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (!registerTrigger) return;
    registerTrigger(() => {
      if (!isUploading) {
        fileInputRef.current?.click();
      }
    });
  }, [registerTrigger, isUploading]);

  const validateAndSubmit = async (file: File | undefined) => {
    setValidationError(null);
    if (!file) return;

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
    if (isUploading) return;
    await validateAndSubmit(event.dataTransfer.files?.[0]);
  };

  const handleFileChange = async (
    event: React.ChangeEvent<HTMLInputElement>
  ) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    await validateAndSubmit(file);
  };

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
