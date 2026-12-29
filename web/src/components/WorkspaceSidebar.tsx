import { useEffect, useRef } from "react";
import { Home, LogOut, ShieldCheck, UserPlus, X } from "lucide-react";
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
import type { WorkspaceRole } from "../types/auth";
import {
  getAllowedRoutesForRole,
  type AppRouteId,
  type WorkspaceRouteId,
} from "../types/navigation";

export interface WorkspaceSidebarProps {
  workspaceName: string | null;
  onOpenWorkspaceSelector: () => void;
  activeUserLabel: string;
  activeRoleLabel: string;
  activeRole: WorkspaceRole | null;
  onSignOut: () => void;
  activeRoute: AppRouteId;
  onSelectRoute: (route: WorkspaceRouteId) => void;
  isOpen: boolean;
  onClose: () => void;
  onRestoreFocus?: () => void;
}

const ROUTE_SVG_ICONS: Partial<Record<WorkspaceRouteId, string>> = {
  proposals: navProposalsIcon,
  novelty: navNoveltyIcon,
  "knowledge-graph": navGraphIcon,
  clearance: navClearanceIcon,
  "live-review": navReviewIcon,
  audit: navAuditIcon,
  settings: navSettingsIcon,
};

function renderRouteIcon(routeId: WorkspaceRouteId) {
  const svgSrc = ROUTE_SVG_ICONS[routeId];
  if (svgSrc) {
    return (
      <img
        src={svgSrc}
        alt=""
        aria-hidden="true"
        className="h-[17px] w-[17px] shrink-0"
      />
    );
  }
  if (routeId === "home") {
    return <Home aria-hidden="true" strokeWidth={1.5} className="h-[16px] w-[16px] shrink-0" />;
  }
  if (routeId === "governance") {
    return (
      <ShieldCheck aria-hidden="true" strokeWidth={1.5} className="h-[16px] w-[16px] shrink-0" />
    );
  }
  return <UserPlus aria-hidden="true" strokeWidth={1.5} className="h-[16px] w-[16px] shrink-0" />;
}

export function WorkspaceSidebar({
  workspaceName,
  onOpenWorkspaceSelector,
  activeUserLabel,
  activeRoleLabel,
  activeRole,
  onSignOut,
  activeRoute,
  onSelectRoute,
  isOpen,
  onClose,
  onRestoreFocus,
}: WorkspaceSidebarProps) {
  const closeButtonRef = useRef<HTMLButtonElement | null>(null);
  const wasOpenRef = useRef(false);

  const navRoutes = getAllowedRoutesForRole(activeRole);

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

  const handleNavClick = (routeId: WorkspaceRouteId) => {
    onSelectRoute(routeId);
    onClose();
  };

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
              <X aria-hidden="true" strokeWidth={1.5} className="h-[16px] w-[16px]" />
            </button>
          </div>

          {/* Authenticated Workspace Switcher */}
          <button
            type="button"
            aria-label="Switch workspace"
            onClick={() => {
              onOpenWorkspaceSelector();
              onClose();
            }}
            className="flex h-[52px] w-full shrink-0 items-center justify-between gap-2 rounded-[8px] border border-[#e5e7eb] bg-white px-[12px] text-left transition hover:border-[#d1d5db] hover:bg-[#fafafa] focus:border-[#0f766e] focus:outline-none focus:ring-1 focus:ring-[#0f766e]"
          >
            <div className="flex min-w-0 flex-1 flex-col">
              <span className="text-[11px] font-medium leading-[16px] text-[#4b5563]">
                Workspace
              </span>
              <span className="truncate text-[12px] font-semibold leading-[16px] text-[#111827]">
                {workspaceName ?? "Select a workspace"}
              </span>
            </div>
            <img
              src={chevronUpDownIcon}
              alt=""
              aria-hidden="true"
              className="h-[14px] w-[14px] shrink-0"
            />
          </button>

          {/* Role-Filtered Main Navigation */}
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
              {navRoutes.map((item) => {
                const isActive = item.id === activeRoute;
                return (
                  <li key={item.id}>
                    <button
                      type="button"
                      aria-current={isActive ? "page" : undefined}
                      onClick={() => handleNavClick(item.id)}
                      className={`flex min-h-[40px] w-full items-center gap-[10px] rounded-[6px] px-[12px] py-[8px] text-left text-[13px] leading-[16px] transition ${
                        isActive
                          ? "bg-[#f3f4f6] font-semibold text-[#111827]"
                          : "font-medium text-[#4b5563] hover:bg-[#f3f4f6]/60 hover:text-[#111827]"
                      }`}
                    >
                      {renderRouteIcon(item.id)}
                      <span className="min-w-0 flex-1">{item.label}</span>
                    </button>
                  </li>
                );
              })}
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
                {activeRoleLabel}
              </span>
            </div>
            <button
              type="button"
              aria-label="Sign out"
              title="Sign out"
              onClick={onSignOut}
              className="inline-flex h-[28px] w-[28px] shrink-0 items-center justify-center rounded-[6px] text-[#4b5563] transition hover:bg-[#f3f4f6] hover:text-[#111827]"
            >
              <LogOut aria-hidden="true" strokeWidth={1.5} className="h-[14px] w-[14px]" />
            </button>
          </div>
        </div>
      </aside>
    </>
  );
}
