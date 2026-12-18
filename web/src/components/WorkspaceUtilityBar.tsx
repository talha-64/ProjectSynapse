import React from "react";
import { ArrowLeft, Menu } from "lucide-react";
import chevronRightIcon from "../assets/figma/chevron-right.svg";
import dnaMarkIcon from "../assets/figma/dna-mark.svg";
import downloadIcon from "../assets/figma/download.svg";
import plusIcon from "../assets/figma/plus.svg";
import { getRouteMeta, type WorkspaceRouteId } from "../types/navigation";

export interface WorkspaceUtilityBarProps {
  activeRoute?: WorkspaceRouteId;
  activeProposalLabel: string;
  canExportDna: boolean;
  isUploading: boolean;
  onExportDna: () => void;
  onTriggerUpload: () => void;
  onReturnToProposals?: () => void;
  isDrawerOpen?: boolean;
  onOpenDrawer?: () => void;
  menuButtonRef?: React.RefObject<HTMLButtonElement>;
}

export function WorkspaceUtilityBar({
  activeRoute = "proposals",
  activeProposalLabel,
  canExportDna,
  isUploading,
  onExportDna,
  onTriggerUpload,
  onReturnToProposals,
  isDrawerOpen = false,
  onOpenDrawer,
  menuButtonRef,
}: WorkspaceUtilityBarProps) {
  const isProposals = activeRoute === "proposals";
  const routeMeta = getRouteMeta(activeRoute);

  return (
    <>
      {/* Compact Mobile Header (< lg) */}
      <div className="flex h-[56px] shrink-0 items-center justify-between border-b border-[#e5e7eb] bg-white px-[16px] lg:hidden">
        <div className="flex min-w-0 items-center gap-[10px]">
          <button
            ref={menuButtonRef}
            type="button"
            aria-expanded={isDrawerOpen}
            aria-controls="workspace-drawer"
            aria-label="Open workspace navigation"
            onClick={onOpenDrawer}
            className="inline-flex h-[36px] w-[36px] shrink-0 items-center justify-center rounded-[6px] border border-[#e5e7eb] bg-white text-[#111827] transition hover:bg-[#fafafa]"
          >
            <Menu aria-hidden="true" className="h-[18px] w-[18px]" />
          </button>

          <div className="flex h-[28px] w-[28px] shrink-0 items-center justify-center rounded-[6px] bg-[#111827]">
            <img
              src={dnaMarkIcon}
              alt=""
              aria-hidden="true"
              className="h-[16px] w-[16px] shrink-0"
            />
          </div>

          <span className="truncate text-[14px] font-semibold leading-[20px] text-[#111827]">
            {isProposals ? "Project Synapse" : routeMeta.label}
          </span>
        </div>

        {isProposals ? (
          <button
            type="button"
            onClick={onTriggerUpload}
            disabled={isUploading}
            className="inline-flex h-[32px] shrink-0 items-center gap-[6px] rounded-[6px] bg-[#2563eb] px-[10px] text-[12px] font-semibold leading-[16px] text-white transition hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-60"
          >
            <img
              src={plusIcon}
              alt=""
              aria-hidden="true"
              className="h-[15px] w-[15px] shrink-0"
            />
            <span>Upload</span>
          </button>
        ) : (
          <button
            type="button"
            onClick={onReturnToProposals}
            className="inline-flex h-[32px] shrink-0 items-center gap-[6px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-semibold leading-[16px] text-[#111827] transition hover:bg-[#fafafa]"
          >
            <ArrowLeft aria-hidden="true" className="h-[14px] w-[14px]" />
            <span>Proposals</span>
          </button>
        )}
      </div>

      {/* Desktop Utility Bar (lg+) */}
      <header className="hidden h-[56px] w-full shrink-0 items-center justify-between gap-3 border-b border-[#e5e7eb] bg-white px-[24px] lg:flex">
        <div className="flex min-w-0 items-center gap-[10px]">
          {isProposals ? (
            <>
              <span className="whitespace-nowrap text-[13px] font-semibold leading-[20px] text-[#111827]">
                Proposal Ingestion &amp; DNA Inspector
              </span>
              <img
                src={chevronRightIcon}
                alt=""
                aria-hidden="true"
                className="h-[12px] w-[12px] shrink-0"
              />
              <span className="truncate text-[13px] font-medium leading-[20px] text-[#4b5563]">
                {activeProposalLabel}
              </span>
            </>
          ) : (
            <>
              <span className="whitespace-nowrap text-[13px] font-semibold leading-[20px] text-[#111827]">
                {routeMeta.title}
              </span>
              <img
                src={chevronRightIcon}
                alt=""
                aria-hidden="true"
                className="h-[12px] w-[12px] shrink-0"
              />
              <span className="truncate text-[12px] font-medium leading-[20px] text-[#0f766e]">
                {routeMeta.sliceLabel}
              </span>
            </>
          )}
        </div>

        <div className="flex shrink-0 items-center gap-[8px]">
          {isProposals ? (
            <>
              <button
                type="button"
                onClick={onExportDna}
                disabled={!canExportDna}
                className="inline-flex h-[32px] items-center gap-[8px] rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] text-[12px] font-semibold leading-[16px] text-[#111827] transition hover:bg-[#fafafa] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <img
                  src={downloadIcon}
                  alt=""
                  aria-hidden="true"
                  className="h-[16px] w-[16px] shrink-0"
                />
                <span>Export DNA JSON</span>
              </button>

              <button
                type="button"
                onClick={onTriggerUpload}
                disabled={isUploading}
                className="inline-flex h-[32px] items-center gap-[8px] rounded-[6px] bg-[#2563eb] px-[12px] text-[12px] font-semibold leading-[16px] text-white transition hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-60"
              >
                <img
                  src={plusIcon}
                  alt=""
                  aria-hidden="true"
                  className="h-[16px] w-[16px] shrink-0"
                />
                <span>Upload Proposal</span>
              </button>
            </>
          ) : (
            <button
              type="button"
              onClick={onReturnToProposals}
              className="inline-flex h-[32px] items-center gap-[6px] rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] text-[12px] font-semibold leading-[16px] text-[#111827] transition hover:bg-[#fafafa]"
            >
              <ArrowLeft aria-hidden="true" className="h-[14px] w-[14px]" />
              <span>Return to Proposals</span>
            </button>
          )}
        </div>
      </header>
    </>
  );
}
