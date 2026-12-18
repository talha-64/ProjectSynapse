import { useCallback, useEffect, useRef, useState } from "react";
import { AlertCircle } from "lucide-react";
import { getProposal, ingestProposal, listProposals } from "./api/proposals";
import { ProposalDNAViewer } from "./components/ProposalDNAViewer";
import { ProposalListSidebar } from "./components/ProposalListSidebar";
import { ProposalUploadZone } from "./components/ProposalUploadZone";
import { WorkspaceSidebar } from "./components/WorkspaceSidebar";
import { WorkspaceUtilityBar } from "./components/WorkspaceUtilityBar";
import { AuditBenchmarksView } from "./components/views/AuditBenchmarksView";
import { KnowledgeGraphView } from "./components/views/KnowledgeGraphView";
import { LiveReviewView } from "./components/views/LiveReviewView";
import { NoveltySimilarityView } from "./components/views/NoveltySimilarityView";
import { PitchClearanceView } from "./components/views/PitchClearanceView";
import { SettingsView } from "./components/views/SettingsView";
import {
  parseHashRoute,
  routeToHash,
  type WorkspaceRouteId,
} from "./types/navigation";
import type { ProposalDetail, ProposalSummary } from "./types/proposal";

export function App() {
  const [activeRoute, setActiveRoute] = useState<WorkspaceRouteId>(() =>
    typeof window !== "undefined"
      ? parseHashRoute(window.location.hash)
      : "proposals"
  );
  const [tenantId, setTenantId] = useState("default-university");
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

  useEffect(() => {
    const handleHashChange = () => {
      setActiveRoute(parseHashRoute(window.location.hash));
    };
    window.addEventListener("hashchange", handleHashChange);
    return () => window.removeEventListener("hashchange", handleHashChange);
  }, []);

  const handleSelectRoute = useCallback((route: WorkspaceRouteId) => {
    setActiveRoute(route);
    const targetHash = routeToHash(route);
    if (typeof window !== "undefined" && window.location.hash !== targetHash) {
      window.location.hash = targetHash;
    }
  }, []);

  const registerUploadTrigger = useCallback((trigger: () => void) => {
    uploadTriggerRef.current = trigger;
  }, []);

  const handleCloseDrawer = useCallback(() => {
    setIsDrawerOpen(false);
  }, []);

  const handleRestoreMenuFocus = useCallback(() => {
    menuButtonRef.current?.focus();
  }, []);

  const refreshList = useCallback(async (activeTenant: string) => {
    setIsLoadingList(true);
    setErrorMessage(null);
    try {
      const response = await listProposals(activeTenant);
      setProposals(response.items);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load proposals."
      );
    } finally {
      setIsLoadingList(false);
    }
  }, []);

  useEffect(() => {
    setSelectedProposal(null);
    void refreshList(tenantId);
  }, [tenantId, refreshList]);

  const handleSelect = async (proposalId: string) => {
    setErrorMessage(null);
    setMobileView("inspector");
    try {
      const detail = await getProposal(proposalId, tenantId);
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
      const created = await ingestProposal(file, tenantId);
      setSelectedProposal(created);
      setMobileView("inspector");
      await refreshList(tenantId);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Proposal ingestion failed."
      );
      await refreshList(tenantId);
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

  const activeUserLabel =
    selectedProposal?.uploaded_by ||
    proposals[0]?.uploaded_by ||
    "Workspace Submitter";

  return (
    <div className="flex h-screen h-[100dvh] w-full flex-col overflow-hidden bg-white text-[#111827] lg:flex-row">
      <WorkspaceSidebar
        tenantId={tenantId}
        onTenantChange={setTenantId}
        activeUserLabel={activeUserLabel}
        activeRoute={activeRoute}
        onSelectRoute={handleSelectRoute}
        isOpen={isDrawerOpen}
        onClose={handleCloseDrawer}
        onRestoreFocus={handleRestoreMenuFocus}
      />

      <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden bg-white">
        <WorkspaceUtilityBar
          activeRoute={activeRoute}
          activeProposalLabel={activeProposalLabel}
          canExportDna={Boolean(selectedProposal?.dna)}
          isUploading={isUploading}
          onExportDna={handleExportDna}
          onTriggerUpload={() => uploadTriggerRef.current?.()}
          onReturnToProposals={() => handleSelectRoute("proposals")}
          isDrawerOpen={isDrawerOpen}
          onOpenDrawer={() => setIsDrawerOpen(true)}
          menuButtonRef={menuButtonRef}
        />

        {/* Mobile Pane Switcher (< lg) — Proposals route only */}
        {activeRoute === "proposals" && (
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
                className="h-[15px] w-[15px] shrink-0"
              />
              <span>{errorMessage}</span>
            </div>
          </div>
        )}

        <main className="flex min-h-0 flex-1 flex-col overflow-hidden lg:flex-row">
          {activeRoute === "proposals" && (
            <>
              {/* Left Ingestion & Independently Scrollable Submissions Pane */}
              <div
                className={`${
                  mobileView === "list" ? "flex" : "hidden lg:flex"
                } min-h-0 w-full flex-1 flex-col gap-[20px] overflow-hidden bg-white px-[20px] pb-[16px] pt-[20px] lg:w-[408px] lg:flex-none lg:shrink-0 lg:border-r lg:border-[#e5e7eb] lg:px-[24px] lg:pt-[24px]`}
              >
                <div className="shrink-0">
                  <ProposalUploadZone
                    isUploading={isUploading}
                    onUpload={handleUpload}
                    latestFile={latestFile}
                    registerTrigger={registerUploadTrigger}
                  />
                </div>

                <ProposalListSidebar
                  proposals={proposals}
                  selectedId={selectedProposal?.id ?? null}
                  isLoading={isLoadingList}
                  onSelect={handleSelect}
                />
              </div>

              {/* Right Independently Scrollable Proposal DNA Inspector Pane */}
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

          {activeRoute === "novelty" && (
            <NoveltySimilarityView selectedProposal={selectedProposal} />
          )}

          {activeRoute === "knowledge-graph" && <KnowledgeGraphView />}

          {activeRoute === "clearance" && (
            <PitchClearanceView selectedProposal={selectedProposal} />
          )}

          {activeRoute === "live-review" && (
            <LiveReviewView selectedProposal={selectedProposal} />
          )}

          {activeRoute === "audit" && (
            <AuditBenchmarksView tenantId={tenantId} proposals={proposals} />
          )}

          {activeRoute === "settings" && (
            <SettingsView
              tenantId={tenantId}
              onTenantChange={setTenantId}
              selectedProposal={selectedProposal}
            />
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
