import { useCallback, useEffect, useState } from "react";
import { AlertCircle, Building2, Sparkles } from "lucide-react";
import { getProposal, ingestProposal, listProposals } from "./api/proposals";
import { ProposalDNAViewer } from "./components/ProposalDNAViewer";
import { ProposalListSidebar } from "./components/ProposalListSidebar";
import { ProposalUploadZone } from "./components/ProposalUploadZone";
import type { ProposalDetail, ProposalSummary } from "./types/proposal";

export function App() {
  const [tenantId, setTenantId] = useState("default-university");
  const [proposals, setProposals] = useState<ProposalSummary[]>([]);
  const [selectedProposal, setSelectedProposal] =
    useState<ProposalDetail | null>(null);
  const [isLoadingList, setIsLoadingList] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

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

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold text-slate-900">
                ProjectSynapse
              </h1>
              <p className="text-xs text-slate-500">
                Proposal Intelligence &amp; DNA Extraction Portal
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Building2 className="h-4 w-4 text-slate-400" />
            <label
              htmlFor="tenant-input"
              className="text-xs font-medium text-slate-600"
            >
              Tenant Workspace:
            </label>
            <input
              id="tenant-input"
              type="text"
              value={tenantId}
              onChange={(e) => setTenantId(e.target.value)}
              className="w-44 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-6">
        {errorMessage && (
          <div
            role="alert"
            className="mb-5 flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
          >
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-6 lg:col-span-4">
            <ProposalUploadZone
              isUploading={isUploading}
              onUpload={handleUpload}
            />
            <ProposalListSidebar
              proposals={proposals}
              selectedId={selectedProposal?.id ?? null}
              isLoading={isLoadingList}
              onSelect={handleSelect}
            />
          </div>

          <div className="lg:col-span-8">
            <ProposalDNAViewer proposal={selectedProposal} />
          </div>
        </div>
      </main>
    </div>
  );
}

export default App;
