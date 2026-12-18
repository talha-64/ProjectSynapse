import { useEffect, useRef } from "react";
import { X } from "lucide-react";
import chevronDownIcon from "../assets/figma/chevron-down.svg";
import chevronUpDownIcon from "../assets/figma/chevron-up-down.svg";
import dnaMarkIcon from "../assets/figma/dna-mark.svg";
import navAuditIcon from "../assets/figma/nav-audit.svg";
import navClearanceIcon from "../assets/figma/nav-clearance.svg";
import navGraphIcon from "../assets/figma/nav-graph.svg";
import navNoveltyIcon from "../assets/figma/nav-novelty.svg";
import navProposalsIcon from "../assets/figma/nav-proposals.svg";
import navReviewIcon from "../assets/figma/nav-review.svg";
import navSettingsIcon from "../assets/figma/nav-settings.svg";
import userIcon from "../assets/figma/user.svg";

export interface WorkspaceSidebarProps {
  tenantId: string;
  onTenantChange: (tenantId: string) => void;
  activeUserLabel?: string;
  isOpen: boolean;
  onClose: () => void;
  onRestoreFocus?: () => void;
}

interface NavItem {
  label: string;
  icon: string;
  active?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Proposals", icon: navProposalsIcon, active: true },
  { label: "Novelty & Similarity", icon: navNoveltyIcon },
  { label: "Knowledge Graph & Idea Space", icon: navGraphIcon },
  { label: "Pitch & IP Clearance", icon: navClearanceIcon },
  { label: "Live Review & Calibration", icon: navReviewIcon },
  { label: "Audit & Benchmarks", icon: navAuditIcon },
  { label: "Settings", icon: navSettingsIcon },
];

export function WorkspaceSidebar({
  tenantId,
  onTenantChange,
  activeUserLabel = "Workspace Submitter",
  isOpen,
  onClose,
  onRestoreFocus,
}: WorkspaceSidebarProps) {
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const wasOpenRef = useRef(false);

  useEffect(() => {
    if (!isOpen) {
      if (wasOpenRef.current) {
        wasOpenRef.current = false;
        onRestoreFocus?.();
      }
      return;
    }

    wasOpenRef.current = true;
    const isMobileViewport =
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function" &&
      window.matchMedia("(max-width: 1023px)").matches;
    if (isMobileViewport) {
      closeButtonRef.current?.focus();
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    };

    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, onClose, onRestoreFocus]);

  return (
    <>
      {isOpen && (
        <div
          aria-hidden="true"
          data-testid="workspace-drawer-backdrop"
          onClick={onClose}
          className="fixed inset-0 z-30 bg-[#111827]/40 lg:hidden"
        />
      )}

      <aside
        id="workspace-drawer"
        role={isOpen ? "dialog" : undefined}
        aria-modal={isOpen ? true : undefined}
        aria-label="Workspace navigation"
        className={`${
          isOpen
            ? "fixed inset-y-0 left-0 z-40 flex w-[264px] max-w-[85vw] overscroll-contain shadow-xl"
            : "hidden lg:flex"
        } flex-col justify-between overflow-hidden border-r border-[#e5e7eb] bg-[#fafafa] px-[16px] pb-[16px] pt-[20px] lg:static lg:z-auto lg:h-full lg:w-[240px] lg:shrink-0 lg:shadow-none`}
      >
        <div className="flex min-h-0 flex-1 flex-col gap-[24px] overflow-hidden">
          {/* Project Synapse identity + mobile close */}
          <div className="flex shrink-0 items-center justify-between gap-2 px-[8px]">
            <div className="flex min-w-0 items-center gap-[10px]">
              <div className="flex h-[32px] w-[32px] shrink-0 items-center justify-center rounded-[8px] bg-[#111827]">
                <img
                  src={dnaMarkIcon}
                  alt=""
                  aria-hidden="true"
                  className="h-[18px] w-[18px] shrink-0"
                />
              </div>
              <span className="truncate whitespace-nowrap text-[15px] font-semibold leading-[20px] text-[#111827]">
                Project Synapse
              </span>
            </div>

            <button
              ref={closeButtonRef}
              type="button"
              aria-label="Close workspace navigation"
              onClick={onClose}
              className="inline-flex h-[32px] w-[32px] shrink-0 items-center justify-center rounded-[6px] text-[#4b5563] transition hover:bg-[#f3f4f6] hover:text-[#111827] lg:hidden"
            >
              <X aria-hidden="true" className="h-[16px] w-[16px]" />
            </button>
          </div>

          {/* Single #tenant-input Workspace selector */}
          <div className="flex h-[52px] w-full shrink-0 items-center justify-between gap-2 rounded-[8px] border border-[#e5e7eb] bg-white px-[12px] focus-within:border-[#0f766e] focus-within:ring-1 focus-within:ring-[#0f766e]">
            <div className="flex min-w-0 flex-1 flex-col">
              <label
                htmlFor="tenant-input"
                className="text-[11px] font-medium leading-[16px] text-[#4b5563]"
              >
                Workspace
              </label>
              <input
                id="tenant-input"
                type="text"
                value={tenantId}
                onChange={(e) => onTenantChange(e.target.value)}
                className="w-full truncate bg-transparent text-[12px] font-semibold leading-[16px] text-[#111827] focus:outline-none"
              />
            </div>
            <img
              src={chevronUpDownIcon}
              alt=""
              aria-hidden="true"
              className="h-[14px] w-[14px] shrink-0"
            />
          </div>

          {/* Main navigation */}
          <nav
            aria-label="Main navigation"
            className="flex min-h-0 flex-1 flex-col gap-[4px] overflow-y-auto"
          >
            <div className="shrink-0 pb-[4px] pl-[12px]">
              <span className="text-[10px] font-semibold uppercase leading-[16px] tracking-[0.1em] text-[#4b5563]">
                WORKSPACE
              </span>
            </div>
            <ul className="flex flex-col gap-[4px]">
              {NAV_ITEMS.map((item) => (
                <li key={item.label}>
                  {item.active ? (
                    <button
                      type="button"
                      aria-current="page"
                      onClick={onClose}
                      className="flex min-h-[40px] w-full items-center gap-[10px] rounded-[6px] bg-[#f3f4f6] px-[12px] py-[8px] text-left text-[13px] font-semibold leading-[16px] text-[#111827]"
                    >
                      <img
                        src={item.icon}
                        alt=""
                        aria-hidden="true"
                        className="h-[17px] w-[17px] shrink-0"
                      />
                      <span className="min-w-0 flex-1">{item.label}</span>
                    </button>
                  ) : (
                    <span
                      aria-disabled="true"
                      title="Available in upcoming feature slices"
                      className="flex min-h-[40px] w-full cursor-default items-center gap-[10px] rounded-[6px] px-[12px] py-[8px] text-[13px] font-medium leading-[16px] text-[#4b5563]"
                    >
                      <img
                        src={item.icon}
                        alt=""
                        aria-hidden="true"
                        className="h-[17px] w-[17px] shrink-0"
                      />
                      <span className="min-w-0 flex-1">{item.label}</span>
                    </span>
                  )}
                </li>
              ))}
            </ul>
          </nav>
        </div>

        {/* Signed-in account footer */}
        <div className="mt-4 flex shrink-0 flex-col gap-[12px]">
          <div className="h-px w-full bg-[#e5e7eb]" />
          <div className="flex w-full items-center gap-[10px] p-[4px]">
            <div className="flex h-[32px] w-[32px] shrink-0 items-center justify-center rounded-[8px] bg-[#f3f4f6]">
              <img
                src={userIcon}
                alt=""
                aria-hidden="true"
                className="h-[16px] w-[16px] shrink-0"
              />
            </div>
            <div className="flex min-w-0 flex-1 flex-col leading-[16px]">
              <span className="truncate text-[13px] font-semibold text-[#111827]">
                {activeUserLabel}
              </span>
              <span className="truncate text-[12px] font-normal text-[#4b5563]">
                Student Submitter
              </span>
            </div>
            <img
              src={chevronDownIcon}
              alt=""
              aria-hidden="true"
              className="h-[14px] w-[14px] shrink-0"
            />
          </div>
        </div>
      </aside>
    </>
  );
}
