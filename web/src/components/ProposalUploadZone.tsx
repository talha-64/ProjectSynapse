import React, { useRef, useState } from "react";
import { AlertCircle, FileUp, Loader2 } from "lucide-react";

interface ProposalUploadZoneProps {
  isUploading: boolean;
  onUpload: (file: File) => Promise<void>;
  maxSizeMb?: number;
}

const ALLOWED_EXTENSIONS = [".pdf", ".docx"];

export function ProposalUploadZone({
  isUploading,
  onUpload,
  maxSizeMb = 20,
}: ProposalUploadZoneProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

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
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-700">
          Ingest Proposal
        </h2>
        <span className="text-xs text-slate-500">PDF or DOCX · Max {maxSizeMb} MB</span>
      </div>

      <div
        role="button"
        tabIndex={0}
        aria-label="Upload proposal file"
        onClick={() => !isUploading && fileInputRef.current?.click()}
        onKeyDown={(e) => {
          if ((e.key === "Enter" || e.key === " ") && !isUploading) {
            fileInputRef.current?.click();
          }
        }}
        onDragOver={(e) => {
          e.preventDefault();
          if (!isUploading) setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`flex cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed px-4 py-8 text-center transition ${
          isDragging
            ? "border-indigo-500 bg-indigo-50/70"
            : "border-slate-300 bg-slate-50/60 hover:border-indigo-400 hover:bg-indigo-50/30"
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
            <Loader2 className="mb-2 h-8 w-8 animate-spin text-indigo-600" />
            <p className="text-sm font-medium text-slate-800">
              Parsing &amp; Extracting Proposal DNA...
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Uploading to tenant storage and analyzing document structure
            </p>
          </>
        ) : (
          <>
            <FileUp className="mb-2 h-8 w-8 text-indigo-600" />
            <p className="text-sm font-medium text-slate-800">
              Drag &amp; drop a proposal here, or{" "}
              <span className="text-indigo-600 underline">browse</span>
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Supports multi-section FYP &amp; academic project proposals (.pdf, .docx)
            </p>
          </>
        )}
      </div>

      {validationError && (
        <div
          role="alert"
          className="mt-3 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
        >
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{validationError}</span>
        </div>
      )}
    </div>
  );
}
