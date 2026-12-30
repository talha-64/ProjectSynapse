import React, { useEffect, useState } from "react";
import { AlertCircle, Check, CheckCircle2, Loader2, Shield } from "lucide-react";
import { getWorkspaceRBAC, updateWorkspaceSettings } from "../../api/workspaces";
import type { RolePermissionRow, WorkspaceRBACResponse } from "../../types/auth";

interface SettingsViewProps {
  onSettingsSaved?: (patch: {
    max_upload_size_mb: number;
    min_similarity_score_pct: number;
    active_fyp_tenure?: string;
  }) => void;
}

function PermissionCell({ value }: { value: string | null }) {
  if (value === "allowed") {
    return (
      <span className="inline-flex items-center justify-center text-[#065f46]" aria-label="Allowed">
        <Check strokeWidth={2} className="h-[15px] w-[15px]" />
      </span>
    );
  }
  if (!value) {
    return (
      <span className="text-[11px] font-normal leading-[16px] text-[#4b5563]" aria-label="Not allowed">
        —
      </span>
    );
  }
  return (
    <span className="text-[11px] font-normal leading-[16px] text-[#4b5563]">
      {value}
    </span>
  );
}

export function SettingsView({ onSettingsSaved }: SettingsViewProps) {
  const [rbac, setRbac] = useState<WorkspaceRBACResponse | null>(null);
  const [maxUploadMb, setMaxUploadMb] = useState<number>(50);
  const [minSimilarityPct, setMinSimilarityPct] = useState<number>(15);
  const [activeFypTenure, setActiveFypTenure] = useState<string>("Fall 2026");
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [isSaving, setIsSaving] = useState<boolean>(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState<boolean>(false);

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    setErrorMessage(null);

    getWorkspaceRBAC()
      .then((data) => {
        if (cancelled) return;
        setRbac(data);
        setMaxUploadMb(data.settings.max_upload_size_mb);
        setMinSimilarityPct(data.settings.min_similarity_score_pct);
        setActiveFypTenure(data.settings.active_fyp_tenure ?? "Fall 2026");
      })
      .catch((err) => {
        if (cancelled) return;
        setErrorMessage(
          err instanceof Error
            ? err.message
            : "Failed to load tenant RBAC settings."
        );
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const canManage = Boolean(rbac?.can_manage_settings);

  const handleSave = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!canManage) return;
    setErrorMessage(null);
    setSaveSuccess(false);

    if (maxUploadMb < 1 || maxUploadMb > 200) {
      setErrorMessage("Maximum upload size must be between 1 and 200 MB.");
      return;
    }
    if (minSimilarityPct < 0 || minSimilarityPct > 100) {
      setErrorMessage("Minimum similarity score must be between 0% and 100%.");
      return;
    }
    if (activeFypTenure.trim().length < 4) {
      setErrorMessage(
        "Active FYP tenure must be at least 4 characters (e.g., '2026' or '2026–2027')."
      );
      return;
    }

    setIsSaving(true);
    try {
      const updated = await updateWorkspaceSettings({
        max_upload_size_mb: maxUploadMb,
        min_similarity_score_pct: minSimilarityPct,
        active_fyp_tenure: activeFypTenure.trim(),
      });
      setRbac(updated);
      setMaxUploadMb(updated.settings.max_upload_size_mb);
      setMinSimilarityPct(updated.settings.min_similarity_score_pct);
      setActiveFypTenure(updated.settings.active_fyp_tenure ?? activeFypTenure.trim());
      setSaveSuccess(true);
      onSettingsSaved?.({
        max_upload_size_mb: updated.settings.max_upload_size_mb,
        min_similarity_score_pct: updated.settings.min_similarity_score_pct,
        active_fyp_tenure: updated.settings.active_fyp_tenure,
      });
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Failed to save tenant configuration."
      );
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading) {
    return (
      <section
        aria-label="Tenant & RBAC Settings"
        className="flex h-full min-h-0 w-full items-center justify-center bg-white p-[24px]"
      >
        <div className="flex items-center gap-[8px] text-[13px] text-[#4b5563]">
          <Loader2 strokeWidth={1.5} className="h-[16px] w-[16px] animate-spin" />
          <span>Loading tenant permissions and configuration...</span>
        </div>
      </section>
    );
  }

  const permissions: RolePermissionRow[] = rbac?.permissions ?? [];

  return (
    <section
      aria-label="Tenant & RBAC Settings"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto bg-white lg:flex-row lg:overflow-hidden"
    >
      {/* Left Pane: Role Permissions Matrix (Figma 21:163 — 704px proportion) */}
      <div className="flex min-w-0 flex-1 flex-col gap-[12px] px-[20px] pb-[20px] pt-[24px] lg:overflow-y-auto lg:px-[24px] lg:pt-[28px]">
        <div className="flex flex-col gap-[2px]">
          <h1 className="text-[18px] font-semibold leading-[24px] text-[#111827]">
            Role permissions
          </h1>
          <p className="text-[12px] font-normal leading-[16px] text-[#4b5563]">
            Access applies only within the current tenant.
          </p>
        </div>

        <div className="w-full overflow-x-auto">
          <table className="w-full min-w-[560px] border-collapse text-left">
            <thead>
              <tr className="h-[42px] border-y border-[#e5e7eb] bg-[#fafafa]">
                <th className="px-[8px] text-[11px] font-semibold leading-[16px] text-[#4b5563]">
                  Permission
                </th>
                <th className="w-[124px] px-[6px] text-center text-[11px] font-semibold leading-[16px] text-[#4b5563]">
                  Student Submitter
                </th>
                <th className="w-[104px] px-[6px] text-center text-[11px] font-semibold leading-[16px] text-[#4b5563]">
                  Supervisor
                </th>
                <th className="w-[124px] px-[6px] text-center text-[11px] font-semibold leading-[16px] text-[#4b5563]">
                  Faculty Evaluator
                </th>
                <th className="w-[96px] px-[6px] text-center text-[11px] font-semibold leading-[16px] text-[#4b5563]">
                  Tenant Admin
                </th>
              </tr>
            </thead>
            <tbody>
              {permissions.map((row) => (
                <tr key={row.key} className="h-[48px] border-b border-[#e5e7eb]">
                  <td className="px-[8px] text-[12px] font-medium leading-[16px] text-[#111827]">
                    {row.label}
                  </td>
                  <td className="px-[6px] text-center">
                    <PermissionCell value={row.student_submitter} />
                  </td>
                  <td className="px-[6px] text-center">
                    <PermissionCell value={row.supervisor} />
                  </td>
                  <td className="px-[6px] text-center">
                    <PermissionCell value={row.faculty_evaluator} />
                  </td>
                  <td className="px-[6px] text-center">
                    <PermissionCell value={row.tenant_admin} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="flex items-center gap-[6px] text-[11px] font-normal leading-[16px] text-[#4b5563]">
          <Check strokeWidth={2} className="h-[13px] w-[13px] text-[#065f46]" />
          <span>Allowed within tenant</span>
          <span aria-hidden="true">·</span>
          <span>— Unchecked: not allowed</span>
        </div>

        {(rbac?.scope_rules ?? []).length > 0 && (
          <div className="mt-[8px] rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[14px]">
            <h2 className="text-[12px] font-semibold text-[#111827]">
              Scope and capability rules
            </h2>
            <ul className="mt-[6px] list-disc space-y-[4px] pl-[16px] text-[11px] leading-[16px] text-[#4b5563]">
              {(rbac?.scope_rules ?? []).map((rule, idx) => (
                <li key={idx}>{rule}</li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Right Pane: Tenant Configuration (Figma 21:164 — 496px on desktop) */}
      <form
        onSubmit={handleSave}
        className="flex w-full shrink-0 flex-col gap-[12px] border-t border-[#e5e7eb] bg-white px-[20px] pb-[20px] pt-[24px] lg:w-[440px] lg:overflow-y-auto lg:border-l lg:border-t-0 lg:px-[24px] lg:pt-[28px] xl:w-[496px]"
      >
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-[18px] font-semibold leading-[24px] text-[#111827]">
            Tenant configuration
          </h2>
          <span className="inline-flex items-center gap-[5px] rounded-[4px] bg-[#ecfdf5] px-[7px] py-[3px] text-[11px] font-semibold leading-[16px] text-[#065f46]">
            <Shield aria-hidden="true" strokeWidth={1.5} className="h-[13px] w-[13px]" />
            <span>
              {rbac?.settings.isolation_enforced ?? true
                ? "Isolation enforced"
                : "Isolation disabled"}
            </span>
          </span>
        </div>

        <p className="text-[12px] font-normal leading-[16px] text-[#4b5563]">
          Proposal records and search results stay within this tenant.
        </p>

        <div className="h-px w-full bg-[#e5e7eb]" />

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

        {saveSuccess && (
          <div
            role="status"
            className="flex items-center gap-[8px] rounded-[6px] bg-[#ecfdf5] px-[12px] py-[10px] text-[12px] font-medium text-[#065f46]"
          >
            <CheckCircle2 aria-hidden="true" strokeWidth={1.5} className="h-[15px] w-[15px]" />
            <span>Tenant configuration saved.</span>
          </div>
        )}

        <div className="flex flex-col gap-[14px]">
          <div className="flex items-center justify-between gap-[12px]">
            <div className="flex flex-col gap-[2px]">
              <label
                htmlFor="max-upload-size-input"
                className="text-[12px] font-semibold leading-[16px] text-[#111827]"
              >
                Maximum upload size
              </label>
              <span className="text-[11px] font-normal leading-[16px] text-[#4b5563]">
                Per PDF or DOCX proposal
              </span>
            </div>

            <div className="flex h-[34px] w-[88px] items-center justify-center gap-[4px] rounded-[6px] border border-[#e5e7eb] bg-white px-[8px] focus-within:border-[#2563eb] focus-within:ring-1 focus-within:ring-[#2563eb]">
              <input
                id="max-upload-size-input"
                type="number"
                min={1}
                max={200}
                disabled={!canManage || isSaving}
                value={maxUploadMb}
                onChange={(e) => {
                  setSaveSuccess(false);
                  setMaxUploadMb(Number(e.target.value));
                }}
                className="w-[44px] bg-transparent text-center tabular-nums text-[12px] font-medium text-[#111827] focus:outline-none disabled:cursor-not-allowed disabled:text-[#4b5563]"
              />
              <span className="text-[11px] font-medium text-[#4b5563]">MB</span>
            </div>
          </div>

          <div className="flex items-center justify-between gap-[12px]">
            <div className="flex flex-col gap-[2px]">
              <label
                htmlFor="min-similarity-input"
                className="text-[12px] font-semibold leading-[16px] text-[#111827]"
              >
                Minimum similarity score
              </label>
              <span className="text-[11px] font-normal leading-[16px] text-[#4b5563]">
                Default threshold for archive matches
              </span>
            </div>

            <div className="flex h-[34px] w-[88px] items-center justify-center gap-[4px] rounded-[6px] border border-[#e5e7eb] bg-white px-[8px] focus-within:border-[#2563eb] focus-within:ring-1 focus-within:ring-[#2563eb]">
              <input
                id="min-similarity-input"
                type="number"
                min={0}
                max={100}
                disabled={!canManage || isSaving}
                value={minSimilarityPct}
                onChange={(e) => {
                  setSaveSuccess(false);
                  setMinSimilarityPct(Number(e.target.value));
                }}
                className="w-[44px] bg-transparent text-center tabular-nums text-[12px] font-medium text-[#111827] focus:outline-none disabled:cursor-not-allowed disabled:text-[#4b5563]"
              />
              <span className="text-[11px] font-medium text-[#4b5563]">%</span>
            </div>
          </div>
          <div className="flex items-center justify-between gap-[12px]">
            <div className="flex flex-col gap-[2px]">
              <label
                htmlFor="active-fyp-tenure-input"
                className="text-[12px] font-semibold leading-[16px] text-[#111827]"
              >
                Active FYP tenure
              </label>
              <span className="text-[11px] font-normal leading-[16px] text-[#4b5563]">
                Locked cohort/year stamped on all new student teams
              </span>
            </div>

            <input
              id="active-fyp-tenure-input"
              type="text"
              maxLength={32}
              disabled={!canManage || isSaving}
              value={activeFypTenure}
              onChange={(e) => {
                setSaveSuccess(false);
                setActiveFypTenure(e.target.value);
              }}
              placeholder="2026–2027"
              className="h-[34px] w-[140px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-right tabular-nums text-[12px] font-medium text-[#111827] focus:border-[#2563eb] focus:outline-none focus:ring-1 focus:ring-[#2563eb] disabled:cursor-not-allowed disabled:bg-[#fafafa] disabled:text-[#4b5563]"
            />
          </div>

          <div className="flex items-center justify-between gap-[12px]">
            <div className="flex flex-col gap-[2px]">
              <span className="text-[12px] font-semibold leading-[16px] text-[#111827]">
                Team size bounds
              </span>
              <span className="text-[11px] font-normal leading-[16px] text-[#4b5563]">
                min_team_size – max_team_size per team
              </span>
            </div>
            <span className="rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] px-[10px] py-[6px] tabular-nums text-[12px] font-medium text-[#111827]">
              {rbac?.settings.min_team_size ?? 2} – {rbac?.settings.max_team_size ?? 4}
            </span>
          </div>
        </div>

        <div className="h-px w-full bg-[#e5e7eb]" />

        <div className="flex flex-wrap items-center justify-between gap-[10px]">
          {!canManage ? (
            <span className="text-[11px] font-medium text-[#4b5563]">
              Tenant Admin role required to edit settings.
            </span>
          ) : (
            <span />
          )}

          <button
            type="submit"
            disabled={!canManage || isSaving}
            className="inline-flex h-[32px] items-center justify-center gap-[6px] rounded-[6px] bg-[#2563eb] px-[12px] py-[8px] text-[12px] font-semibold leading-[16px] text-white transition hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isSaving && (
              <Loader2 strokeWidth={1.5} className="h-[14px] w-[14px] animate-spin" />
            )}
            <span>{isSaving ? "Saving..." : "Save Configuration"}</span>
          </button>
        </div>
      </form>
    </section>
  );
}
