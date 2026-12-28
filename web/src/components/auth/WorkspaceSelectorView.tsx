import { useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  Building2,
  CheckCircle2,
  Circle,
  Loader2,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { formatRoleLabel } from "../../types/auth";

interface WorkspaceSelectorViewProps {
  onWorkspaceEntered: () => void;
}

export function WorkspaceSelectorView({
  onWorkspaceEntered,
}: WorkspaceSelectorViewProps) {
  const { user, workspaces, activeWorkspace, selectWorkspace } = useAuth();
  const [selectedId, setSelectedId] = useState<string>(
    activeWorkspace?.id ?? workspaces[0]?.id ?? ""
  );
  const [isEntering, setIsEntering] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const selectedWorkspace =
    workspaces.find((ws) => ws.id === selectedId) ?? workspaces[0] ?? null;

  const handleEnter = async () => {
    if (!selectedWorkspace) return;
    setErrorMessage(null);
    setIsEntering(true);
    try {
      await selectWorkspace(selectedWorkspace.id);
      onWorkspaceEntered();
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to enter workspace."
      );
    } finally {
      setIsEntering(false);
    }
  };

  const roleBadgeLabel = selectedWorkspace
    ? `${user?.full_name ?? "User"} · ${formatRoleLabel(selectedWorkspace.role)}`
    : user?.full_name ?? "User";

  return (
    <section
      aria-label="Choose a workspace"
      className="flex h-full min-h-0 w-full flex-col items-center justify-center overflow-y-auto bg-[#fafafa] px-[20px] py-[32px]"
    >
      <div className="flex w-full max-w-[792px] flex-col gap-[20px]">
        <div className="flex flex-col gap-[6px]">
          <h1 className="text-[28px] font-semibold leading-[36px] tracking-[-0.025em] text-[#111827] lg:text-[32px] lg:leading-[40px]">
            Choose a workspace
          </h1>
          <p className="text-[13px] font-normal leading-[20px] text-[#4b5563]">
            Select a tenant to continue with the role assigned to you.
          </p>
          <div className="pt-[6px]">
            <span className="inline-flex items-center rounded-[4px] bg-[#f3f4f6] px-[8px] py-[4px] text-[11px] font-semibold leading-[16px] text-[#4b5563]">
              {roleBadgeLabel}
            </span>
          </div>
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-[8px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[12px] py-[10px] text-[12px] text-[#991b1b]"
          >
            <AlertCircle
              aria-hidden="true"
              strokeWidth={1.5}
              className="mt-[1px] h-[15px] w-[15px] shrink-0"
            />
            <span>{errorMessage}</span>
          </div>
        )}

        <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
          <div className="flex items-center justify-between px-[20px] py-[12px]">
            <h2 className="text-[13px] font-semibold leading-[20px] text-[#111827]">
              Available workspaces
            </h2>
            <span className="tabular-nums text-[12px] font-normal leading-[16px] text-[#4b5563]">
              {workspaces.length}{" "}
              {workspaces.length === 1 ? "workspace" : "workspaces"}
            </span>
          </div>

          <div className="h-px w-full bg-[#e5e7eb]" />

          {workspaces.length === 0 ? (
            <div className="px-[20px] py-[28px] text-center text-[13px] text-[#4b5563]">
              No workspaces are assigned to your account yet. Contact your
              Tenant Admin.
            </div>
          ) : (
            <div role="radiogroup" aria-label="Available workspaces">
              {workspaces.map((ws, idx) => {
                const isSelected = ws.id === selectedWorkspace?.id;
                return (
                  <div key={ws.id}>
                    {idx > 0 && <div className="h-px w-full bg-[#e5e7eb]" />}
                    <button
                      type="button"
                      role="radio"
                      aria-checked={isSelected}
                      onClick={() => setSelectedId(ws.id)}
                      className={`flex w-full items-center gap-[12px] px-[20px] py-[18px] text-left transition ${
                        isSelected
                          ? "bg-[#f3f4f6]"
                          : "bg-white hover:bg-[#fafafa]"
                      }`}
                    >
                      {isSelected ? (
                        <CheckCircle2
                          aria-hidden="true"
                          strokeWidth={1.5}
                          className="h-[16px] w-[16px] shrink-0 text-[#2563eb]"
                        />
                      ) : (
                        <Circle
                          aria-hidden="true"
                          strokeWidth={1.5}
                          className="h-[16px] w-[16px] shrink-0 text-[#9ca3af]"
                        />
                      )}

                      <div className="flex h-[36px] w-[36px] shrink-0 items-center justify-center rounded-[6px] border border-[#e5e7eb] bg-white">
                        <Building2
                          aria-hidden="true"
                          strokeWidth={1.5}
                          className="h-[16px] w-[16px] text-[#4b5563]"
                        />
                      </div>

                      <div className="flex min-w-0 flex-1 flex-col gap-[3px]">
                        <div className="flex flex-wrap items-center gap-[8px]">
                          <span className="text-[14px] font-semibold leading-[20px] text-[#111827]">
                            {ws.name}
                          </span>
                          <span className="rounded-[4px] border border-[#e5e7eb] bg-white px-[6px] py-[1px] text-[10px] font-semibold text-[#4b5563]">
                            {formatRoleLabel(ws.role)}
                          </span>
                        </div>
                        <span className="text-[12px] font-normal leading-[16px] text-[#4b5563]">
                          {ws.description ||
                            "Final Year Project proposals, novelty analysis, and defense reviews."}
                        </span>
                      </div>

                      <div className="flex shrink-0 items-baseline gap-[5px] tabular-nums">
                        <span className="text-[13px] font-semibold leading-[20px] text-[#111827]">
                          {ws.proposal_count}
                        </span>
                        <span className="text-[12px] font-normal leading-[16px] text-[#4b5563]">
                          proposals
                        </span>
                      </div>
                    </button>
                  </div>
                );
              })}
            </div>
          )}

          <div className="h-px w-full bg-[#e5e7eb]" />

          <div className="flex flex-wrap items-center justify-between gap-[12px] px-[20px] py-[16px]">
            <p className="text-[12px] font-normal leading-[16px] text-[#4b5563]">
              Access is based on your assigned workspace role.
            </p>
            <button
              type="button"
              disabled={!selectedWorkspace || isEntering}
              onClick={handleEnter}
              className="inline-flex h-[40px] items-center justify-center gap-[8px] rounded-[6px] bg-[#2563eb] px-[14px] py-[10px] text-[13px] font-semibold leading-[20px] text-white transition hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-60"
            >
              {isEntering ? (
                <Loader2
                  strokeWidth={1.5}
                  className="h-[16px] w-[16px] animate-spin"
                />
              ) : null}
              <span>{isEntering ? "Entering..." : "Enter Workspace"}</span>
              {!isEntering && (
                <ArrowRight
                  aria-hidden="true"
                  strokeWidth={1.5}
                  className="h-[16px] w-[16px]"
                />
              )}
            </button>
          </div>
        </div>
      </div>
    </section>
  );
}
