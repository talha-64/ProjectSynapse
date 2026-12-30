import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle, Loader2, Lock } from "lucide-react";
import {
  deleteProposal,
  getProposal,
  ingestProposal,
  listProposals,
} from "./api/proposals";
import { getMyTeamOverview } from "./api/teams";
import { ProposalDNAViewer } from "./components/ProposalDNAViewer";
import { ProposalListSidebar } from "./components/ProposalListSidebar";
import {
  ProposalUploadZone,
  type UploadGateState,
} from "./components/ProposalUploadZone";
import { WorkspaceSidebar } from "./components/WorkspaceSidebar";
import { WorkspaceUtilityBar } from "./components/WorkspaceUtilityBar";
import { FirstLoginPasswordView } from "./components/auth/FirstLoginPasswordView";
import { ResetPasswordView } from "./components/auth/ResetPasswordView";
import { SignInView } from "./components/auth/SignInView";
import { SignUpView } from "./components/auth/SignUpView";
import { WorkspaceSelectorView } from "./components/auth/WorkspaceSelectorView";
import { AuditBenchmarksView } from "./components/views/AuditBenchmarksView";
import { GovernanceView } from "./components/views/GovernanceView";
import { HomeView } from "./components/views/HomeView";
import { KnowledgeGraphView } from "./components/views/KnowledgeGraphView";
import { LiveReviewView } from "./components/views/LiveReviewView";
import { NoveltySimilarityView } from "./components/views/NoveltySimilarityView";
import { PitchClearanceView } from "./components/views/PitchClearanceView";
import { Restricted403View } from "./components/views/Restricted403View";
import { SettingsView } from "./components/views/SettingsView";
import { StaffProvisioningView } from "./components/views/StaffProvisioningView";
import { useAuth } from "./context/AuthContext";
import {
  canSubmitProposals,
  formatRoleLabel,
  type MyTeamOverview,
} from "./types/auth";
import {
  isAuthRoute,
  isRouteAllowedForRole,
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
    isConvener,
    isAuthenticated,
    isBootstrapping,
    logout,
    updateActiveWorkspaceSettings,
  } = useAuth();

  const [parsedRoute, setParsedRoute] = useState(() =>
    typeof window !== "undefined"
      ? parseHashRoute(window.location.hash)
      : { route: "home" as AppRouteId, query: new URLSearchParams() }
  );
  const [proposals, setProposals] = useState<ProposalSummary[]>([]);
  const [selectedProposal, setSelectedProposal] =
    useState<ProposalDetail | null>(null);
  const [teamOverview, setTeamOverview] = useState<MyTeamOverview | null>(null);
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
    if (!isAuthenticated || !activeWorkspace || user?.must_change_password) return;
    setIsLoadingList(true);
    setErrorMessage(null);
    try {
      const response = await listProposals();
      setProposals(response.items);
      setSelectedProposal((prev) => {
        if (!prev) return null;
        return response.items.some((item) => item.id === prev.id) ? prev : null;
      });
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load proposals."
      );
    } finally {
      setIsLoadingList(false);
    }
  }, [isAuthenticated, activeWorkspace, user?.must_change_password]);

  const refreshTeam = useCallback(async () => {
    if (
      !isAuthenticated ||
      !activeWorkspace ||
      user?.must_change_password ||
      activeRole !== "student_submitter"
    ) {
      setTeamOverview(null);
      return;
    }
    try {
      const overview = await getMyTeamOverview();
      setTeamOverview(overview);
    } catch {
      setTeamOverview(null);
    }
  }, [isAuthenticated, activeWorkspace, user?.must_change_password, activeRole]);

  const handleRefreshTeamAndProposals = useCallback(async () => {
    await Promise.all([refreshTeam(), refreshList()]);
  }, [refreshTeam, refreshList]);

  useEffect(() => {
    if (!isAuthenticated || !activeWorkspace || user?.must_change_password) {
      setProposals([]);
      setSelectedProposal(null);
      setTeamOverview(null);
      return;
    }
    setSelectedProposal(null);
    void refreshList();
    void refreshTeam();
  }, [
    isAuthenticated,
    activeWorkspace?.id,
    user?.must_change_password,
    refreshList,
    refreshTeam,
  ]);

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

  // Hard First-Login Password Change gate (Figma 105:1539)
  if (user?.must_change_password) {
    return <FirstLoginPasswordView onComplete={navigateHash} />;
  }

  const effectiveRoute: AppRouteId = isAuthRoute(parsedRoute.route)
    ? activeWorkspace
      ? "home"
      : "workspaces"
    : !activeWorkspace
      ? "workspaces"
      : parsedRoute.route;

  const isForbiddenRoute =
    effectiveRoute !== "workspaces" &&
    !isAuthRoute(effectiveRoute) &&
    !isRouteAllowedForRole(effectiveRoute as WorkspaceRouteId, activeRole);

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
  const roleAllowsUpload = canSubmitProposals(activeRole);
  const maxUploadSizeMb = activeWorkspace?.max_upload_size_mb ?? 50;

  // Hard Supervisor Upload Gate state for students (Figma 106:1537)
  const allowSupervisorBypass = Boolean(
    activeWorkspace?.allow_upload_without_supervisor ||
      teamOverview?.allow_upload_without_supervisor
  );
  const supervisorGateBypassed = Boolean(
    !teamOverview?.team?.supervisor_user_id && allowSupervisorBypass
  );
  const studentUploadGate: UploadGateState | null =
    activeRole === "student_submitter"
      ? {
          isLocked:
            !teamOverview?.team ||
            (!teamOverview.team.upload_unlocked && !allowSupervisorBypass),
          teamCreated: Boolean(teamOverview?.team),
          supervisorAssigned: Boolean(teamOverview?.team?.supervisor_user_id),
          supervisorGateBypassed,
          cohortLabel: teamOverview?.team?.cohort,
          statusLabel: teamOverview?.team
            ? teamOverview.team.status.replace("_", " ")
            : "No team yet",
        }
      : null;

  const canDeleteProposal =
    activeRole === "tenant_admin" || activeRole === "faculty_evaluator";

  const handleDeleteProposal = async (proposalId: string, reason?: string) => {
    setErrorMessage(null);
    try {
      await deleteProposal(proposalId, reason);
      const res = await listProposals(30);
      setProposals(res.items);
      if (selectedProposal?.id === proposalId) {
        if (res.items.length > 0) {
          const nextDetail = await getProposal(res.items[0].id);
          setSelectedProposal(nextDetail);
        } else {
          setSelectedProposal(null);
        }
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to delete proposal."
      );
      throw err;
    }
  };

  const canUploadNow = roleAllowsUpload && !studentUploadGate?.isLocked;

  return (
    <div className="flex h-screen h-[100dvh] w-full flex-col overflow-hidden bg-white text-[#111827] lg:flex-row">
      <WorkspaceSidebar
        workspaceName={activeWorkspace?.name ?? null}
        onOpenWorkspaceSelector={() => navigateHash("#/workspaces")}
        activeUserLabel={activeUserLabel}
        activeRoleLabel={activeRoleLabel}
        activeRole={activeRole}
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
          canSubmitProposals={canUploadNow}
          isUploading={isUploading}
          onExportDna={handleExportDna}
          onTriggerUpload={() => uploadTriggerRef.current?.()}
          onReturnToProposals={() => handleSelectRoute("proposals")}
          onSignOut={handleSignOut}
          isDrawerOpen={isDrawerOpen}
          onOpenDrawer={() => setIsDrawerOpen(true)}
          menuButtonRef={menuButtonRef}
        />

        {!isForbiddenRoute && effectiveRoute === "proposals" && (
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
              onWorkspaceEntered={() => navigateHash("#/home")}
            />
          )}

          {isForbiddenRoute && (
            <Restricted403View
              attemptedHash={routeToHash(effectiveRoute)}
              activeRole={activeRole}
              onBackToHome={() => handleSelectRoute("home")}
              onViewPermissions={() => handleSelectRoute("settings")}
            />
          )}

          {!isForbiddenRoute && effectiveRoute === "home" && (
            <HomeView
              workspaceName={activeWorkspace?.name ?? "Workspace"}
              activeRole={activeRole}
              isConvener={isConvener}
              proposals={proposals}
              teamOverview={teamOverview}
              onRefreshTeam={handleRefreshTeamAndProposals}
              onNavigateRoute={handleSelectRoute}
            />
          )}

          {!isForbiddenRoute && effectiveRoute === "proposals" && (
            <>
              <div
                className={`${
                  mobileView === "list" ? "flex" : "hidden lg:flex"
                } min-h-0 w-full flex-1 flex-col gap-[20px] overflow-hidden bg-white px-[20px] pb-[16px] pt-[20px] lg:w-[408px] lg:flex-none lg:shrink-0 lg:border-r lg:border-[#e5e7eb] lg:px-[24px] lg:pt-[24px]`}
              >
                <div className="shrink-0">
                  {roleAllowsUpload ? (
                    <ProposalUploadZone
                      isUploading={isUploading}
                      onUpload={handleUpload}
                      latestFile={latestFile}
                      maxSizeMb={maxUploadSizeMb}
                      uploadGate={studentUploadGate}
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
                        (with assigned supervisor) and Tenant Admin roles.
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
                  canDelete={canDeleteProposal}
                  onDeleteProposal={handleDeleteProposal}
                />
              </div>
            </>
          )}

          {!isForbiddenRoute && effectiveRoute === "novelty" && (
            <NoveltySimilarityView
              selectedProposal={selectedProposal}
              proposals={proposals}
              defaultThresholdPct={
                activeWorkspace?.min_similarity_score_pct ?? 15
              }
              onSelectProposal={(id) => void handleSelect(id)}
              onOpenProposalDna={(id) => {
                void handleSelect(id);
                handleSelectRoute("proposals");
              }}
              onNavigate={navigateHash}
            />
          )}

          {!isForbiddenRoute && effectiveRoute === "knowledge-graph" && (
            <KnowledgeGraphView />
          )}

          {!isForbiddenRoute && effectiveRoute === "clearance" && (
            <PitchClearanceView selectedProposal={selectedProposal} />
          )}

          {!isForbiddenRoute && effectiveRoute === "live-review" && (
            <LiveReviewView
              selectedProposal={selectedProposal}
              onCalibrationApplied={() => void refreshList()}
            />
          )}

          {!isForbiddenRoute && effectiveRoute === "audit" && (
            <AuditBenchmarksView
              tenantId={activeWorkspace?.slug ?? "default-university"}
              proposals={proposals}
            />
          )}

          {!isForbiddenRoute && effectiveRoute === "governance" && (
            <GovernanceView />
          )}

          {!isForbiddenRoute && effectiveRoute === "staff-provisioning" && (
            <StaffProvisioningView />
          )}

          {!isForbiddenRoute && effectiveRoute === "settings" && (
            <SettingsView onSettingsSaved={updateActiveWorkspaceSettings} />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
