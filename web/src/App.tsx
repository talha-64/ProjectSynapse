import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, Loader2, Lock } from "lucide-react";
import { getProposal, ingestProposal, listProposals } from "./api/proposals";
import { ProposalDNAViewer } from "./components/ProposalDNAViewer";
import { ProposalListSidebar } from "./components/ProposalListSidebar";
import { ProposalUploadZone } from "./components/ProposalUploadZone";
import { WorkspaceSidebar } from "./components/WorkspaceSidebar";
import { WorkspaceUtilityBar } from "./components/WorkspaceUtilityBar";
import { ResetPasswordView } from "./components/auth/ResetPasswordView";
import { SignInView } from "./components/auth/SignInView";
import { SignUpView } from "./components/auth/SignUpView";
import { WorkspaceSelectorView } from "./components/auth/WorkspaceSelectorView";
import { AuditBenchmarksView } from "./components/views/AuditBenchmarksView";
import { KnowledgeGraphView } from "./components/views/KnowledgeGraphView";
import { LiveReviewView } from "./components/views/LiveReviewView";
import { NoveltySimilarityView } from "./components/views/NoveltySimilarityView";
import { PitchClearanceView } from "./components/views/PitchClearanceView";
import { SettingsView } from "./components/views/SettingsView";
import { useAuth } from "./context/AuthContext";
import { canSubmitProposals, formatRoleLabel } from "./types/auth";
import {
  isAuthRoute,
  parseHashRoute,
  routeToHash,
  type AppRouteId,
  type WorkspaceRouteId,
} from "./types/navigation";
import type { ProposalDetail, ProposalSummary } from "./types/proposal";

export function App() {
  const {
    user,
    activeWorkspace,
    activeRole,
    isAuthenticated,
    isBootstrapping,
    logout,
    updateActiveWorkspaceSettings,
  } = useAuth();

  const [parsedRoute, setParsedRoute] = useState(() =>
    typeof window !== "undefined"
      ? parseHashRoute(window.location.hash)
      : { route: "proposals" as AppRouteId, query: new URLSearchParams() }
  );
  const [proposals, setProposals] = useState<ProposalSummary[]>([]);
  const [selectedProposal, setSelectedProposal] =
    useState<ProposalDetail | null>(null);
  const [isLoadingList, setIsLoadingList] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const [mobileView, setMobileView] = useState<"list" | "inspector">("list");

  const uploadTriggerRef = useRef<(() => void) | null>(null);
  const menuButtonRef = useRef<HTMLButtonElement>(null);

  const navigateHash = useCallback((targetHash: string) => {
    setParsedRoute(parseHashRoute(targetHash));
    if (typeof window !== "undefined" && window.location.hash !== targetHash) {
      window.location.hash = targetHash;
    }
  }, []);

  useEffect(() => {
    const handleHashChange = () => {
      setParsedRoute(parseHashRoute(window.location.hash));
    };
    window.addEventListener("hashchange", handleHashChange);
    return () => window.removeEventListener("hashchange", handleHashChange);
  }, []);

  const handleSelectRoute = useCallback(
    (route: WorkspaceRouteId) => {
      if (!activeWorkspace) {
        navigateHash("#/workspaces");
        return;
      }
      navigateHash(routeToHash(route));
    },
    [activeWorkspace, navigateHash]
  );

  const registerUploadTrigger = useCallback((trigger: () => void) => {
    uploadTriggerRef.current = trigger;
  }, []);

  const handleCloseDrawer = useCallback(() => {
    setIsDrawerOpen(false);
  }, []);

  const handleRestoreMenuFocus = useCallback(() => {
    menuButtonRef.current?.focus();
  }, []);

  const refreshList = useCallback(async () => {
    if (!isAuthenticated || !activeWorkspace) return;
    setIsLoadingList(true);
    setErrorMessage(null);
    try {
      const response = await listProposals();
      setProposals(response.items);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load proposals."
      );
    } finally {
      setIsLoadingList(false);
    }
  }, [isAuthenticated, activeWorkspace]);

  useEffect(() => {
    if (!isAuthenticated || !activeWorkspace) {
      setProposals([]);
      setSelectedProposal(null);
      return;
    }
    setSelectedProposal(null);
    void refreshList();
  }, [isAuthenticated, activeWorkspace?.id, refreshList]);

  const handleSelect = async (proposalId: string) => {
    setErrorMessage(null);
    setMobileView("inspector");
    try {
      const detail = await getProposal(proposalId);
      setSelectedProposal(detail);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load proposal details."
      );
    }
  };

  const handleUpload = async (file: File) => {
    setIsUploading(true);
    setErrorMessage(null);
    try {
      const created = await ingestProposal(file);
      setSelectedProposal(created);
      setMobileView("inspector");
      await refreshList();
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Proposal ingestion failed."
      );
      await refreshList();
    } finally {
      setIsUploading(false);
    }
  };

  const handleExportDna = () => {
    if (!selectedProposal?.dna) return;
    const json = JSON.stringify(selectedProposal.dna, null, 2);
    const blob = new Blob([json], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    const baseName = selectedProposal.original_filename.replace(/\.[^.]+$/, "");
    link.href = url;
    link.download = `${baseName}-dna.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
  };

  const handleSignOut = async () => {
    await logout();
    navigateHash("#/sign-in");
  };

  if (isBootstrapping) {
    return (
      <div className="flex h-screen w-full items-center justify-center bg-[#fafafa] text-[#4b5563]">
        <div className="flex items-center gap-[8px] text-[13px]">
          <Loader2 strokeWidth={1.5} className="h-[16px] w-[16px] animate-spin" />
          <span>Restoring session...</span>
        </div>
      </div>
    );
  }

  // Unauthenticated routes
  if (!isAuthenticated) {
    if (parsedRoute.route === "sign-up") {
      return <SignUpView onNavigate={navigateHash} />;
    }
    if (parsedRoute.route === "reset-password") {
      return (
        <ResetPasswordView
          resetToken={parsedRoute.query.get("token")}
          onNavigate={navigateHash}
        />
      );
    }
    return <SignInView onNavigate={navigateHash} />;
  }

  // Authenticated users visiting public auth routes redirect into workspace
  const effectiveRoute: AppRouteId = isAuthRoute(parsedRoute.route)
    ? activeWorkspace
      ? "proposals"
      : "workspaces"
    : !activeWorkspace
      ? "workspaces"
      : parsedRoute.route;

  const activeProposalLabel =
    selectedProposal?.dna?.title ||
    selectedProposal?.original_filename ||
    "No proposal selected";

  const latestSource = selectedProposal ?? proposals[0] ?? null;
  const latestFile = latestSource
    ? {
        filename: latestSource.original_filename,
        sha256Hash: latestSource.sha256_hash,
      }
    : null;

  const activeUserLabel = user?.full_name ?? "Workspace Member";
  const activeRoleLabel = formatRoleLabel(activeRole);
  const allowUpload = canSubmitProposals(activeRole);
  const maxUploadSizeMb = activeWorkspace?.max_upload_size_mb ?? 50;

  return (
    <div className="flex h-screen h-[100dvh] w-full flex-col overflow-hidden bg-white text-[#111827] lg:flex-row">
      <WorkspaceSidebar
        workspaceName={activeWorkspace?.name ?? null}
        onOpenWorkspaceSelector={() => navigateHash("#/workspaces")}
        activeUserLabel={activeUserLabel}
        activeRoleLabel={activeRoleLabel}
        onSignOut={handleSignOut}
        activeRoute={effectiveRoute}
        onSelectRoute={handleSelectRoute}
        isOpen={isDrawerOpen}
        onClose={handleCloseDrawer}
        onRestoreFocus={handleRestoreMenuFocus}
      />

      <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden bg-white">
        <WorkspaceUtilityBar
          activeRoute={effectiveRoute}
          activeProposalLabel={activeProposalLabel}
          activeUserLabel={activeUserLabel}
          canExportDna={Boolean(selectedProposal?.dna)}
          canSubmitProposals={allowUpload}
          isUploading={isUploading}
          onExportDna={handleExportDna}
          onTriggerUpload={() => uploadTriggerRef.current?.()}
          onReturnToProposals={() => handleSelectRoute("proposals")}
          onSignOut={handleSignOut}
          isDrawerOpen={isDrawerOpen}
          onOpenDrawer={() => setIsDrawerOpen(true)}
          menuButtonRef={menuButtonRef}
        />

        {/* Mobile Pane Switcher (< lg) — Proposals route only */}
        {effectiveRoute === "proposals" && (
          <div
            role="tablist"
            aria-label="Workspace views"
            className="grid shrink-0 grid-cols-2 border-b border-[#e5e7eb] bg-[#fafafa] p-[6px] lg:hidden"
          >
            <button
              type="button"
              role="tab"
              aria-selected={mobileView === "list"}
              onClick={() => setMobileView("list")}
              className={`rounded-[6px] px-[12px] py-[6px] text-[12px] font-semibold transition ${
                mobileView === "list"
                  ? "bg-white text-[#111827] shadow-sm"
                  : "text-[#4b5563] hover:text-[#111827]"
              }`}
            >
              Submissions ({proposals.length})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mobileView === "inspector"}
              onClick={() => setMobileView("inspector")}
              className={`rounded-[6px] px-[12px] py-[6px] text-[12px] font-semibold transition ${
                mobileView === "inspector"
                  ? "bg-white text-[#111827] shadow-sm"
                  : "text-[#4b5563] hover:text-[#111827]"
              }`}
            >
              DNA Inspector
            </button>
          </div>
        )}

        {errorMessage && (
          <div className="shrink-0 border-b border-[#fecaca] bg-[#fef2f2] px-[20px] py-[10px] lg:px-[24px]">
            <div
              role="alert"
              className="flex items-center gap-[8px] text-[13px] text-[#991b1b]"
            >
              <AlertCircle
                aria-hidden="true"
                strokeWidth={1.5}
                className="h-[15px] w-[15px] shrink-0"
              />
              <span>{errorMessage}</span>
            </div>
          </div>
        )}

        <main className="flex min-h-0 flex-1 flex-col overflow-hidden lg:flex-row">
          {effectiveRoute === "workspaces" && (
            <WorkspaceSelectorView
              onWorkspaceEntered={() => navigateHash("#/proposals")}
            />
          )}

          {effectiveRoute === "proposals" && (
            <>
              <div
                className={`${
                  mobileView === "list" ? "flex" : "hidden lg:flex"
                } min-h-0 w-full flex-1 flex-col gap-[20px] overflow-hidden bg-white px-[20px] pb-[16px] pt-[20px] lg:w-[408px] lg:flex-none lg:shrink-0 lg:border-r lg:border-[#e5e7eb] lg:px-[24px] lg:pt-[24px]`}
              >
                <div className="shrink-0">
                  {allowUpload ? (
                    <ProposalUploadZone
                      isUploading={isUploading}
                      onUpload={handleUpload}
                      latestFile={latestFile}
                      maxSizeMb={maxUploadSizeMb}
                      registerTrigger={registerUploadTrigger}
                    />
                  ) : (
                    <div className="flex items-start gap-[10px] rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] px-[14px] py-[12px] text-[12px] leading-[18px] text-[#4b5563]">
                      <Lock
                        aria-hidden="true"
                        strokeWidth={1.5}
                        className="mt-[2px] h-[14px] w-[14px] shrink-0 text-[#4b5563]"
                      />
                      <span>
                        Signed in as{" "}
                        <strong className="font-semibold text-[#111827]">
                          {activeRoleLabel}
                        </strong>
                        . Proposal submission is restricted to Student Submitter
                        and Tenant Admin roles.
                      </span>
                    </div>
                  )}
                </div>

                <ProposalListSidebar
                  proposals={proposals}
                  selectedId={selectedProposal?.id ?? null}
                  isLoading={isLoadingList}
                  onSelect={handleSelect}
                />
              </div>

              <div
                className={`${
                  mobileView === "inspector" ? "flex" : "hidden lg:flex"
                } min-h-0 min-w-0 flex-1 flex-col bg-white lg:overflow-hidden`}
              >
                <ProposalDNAViewer
                  proposal={selectedProposal}
                  onExportDna={handleExportDna}
                  onBackToList={() => setMobileView("list")}
                />
              </div>
            </>
          )}

          {effectiveRoute === "novelty" && (
            <NoveltySimilarityView
              selectedProposal={selectedProposal}
              defaultThresholdPct={
                activeWorkspace?.min_similarity_score_pct ?? 15
              }
            />
          )}

          {effectiveRoute === "knowledge-graph" && <KnowledgeGraphView />}

          {effectiveRoute === "clearance" && (
            <PitchClearanceView selectedProposal={selectedProposal} />
          )}

          {effectiveRoute === "live-review" && (
            <LiveReviewView selectedProposal={selectedProposal} />
          )}

          {effectiveRoute === "audit" && (
            <AuditBenchmarksView
              tenantId={activeWorkspace?.slug ?? "default-university"}
              proposals={proposals}
            />
          )}

          {effectiveRoute === "settings" && (
            <SettingsView onSettingsSaved={updateActiveWorkspaceSettings} />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
