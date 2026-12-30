import { useEffect, useMemo, useState } from "react";
import { AlertCircle, CheckCircle2, Info, Loader2 } from "lucide-react";
import {
  assignTeamSupervisor,
  autoAssignStudentRegistrationId,
  getGovernanceOverview,
  updateStudentRegistrationId,
  upsertCohortIdSeries,
} from "../../api/governance";
import type { GovernanceOverview } from "../../types/auth";

type RosterTab = "teams" | "students";
type StudentFilter = "all" | "unassigned" | "pending_reg";

export function GovernanceView() {
  const [data, setData] = useState<GovernanceOverview | null>(null);
  const [activeTab, setActiveTab] = useState<RosterTab>("teams");
  const [studentFilter, setStudentFilter] = useState<StudentFilter>("all");
  const [isLoading, setIsLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [editingStudentId, setEditingStudentId] = useState<string | null>(null);
  const [regIdDraft, setRegIdDraft] = useState("");
  const [savingId, setSavingId] = useState<string | null>(null);
  const [seriesPrefix, setSeriesPrefix] = useState("FYPCS-F26-RG");
  const [seriesNextSeq, setSeriesNextSeq] = useState(1);
  const [seriesPadWidth, setSeriesPadWidth] = useState(3);
  const [seriesAutoAssign, setSeriesAutoAssign] = useState(true);
  const [savingSeries, setSavingSeries] = useState(false);

  const loadOverview = async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const overview = await getGovernanceOverview();
      setData(overview);
      if (overview.active_id_series) {
        setSeriesPrefix(overview.active_id_series.prefix);
        setSeriesNextSeq(overview.active_id_series.next_sequence);
        setSeriesPadWidth(overview.active_id_series.zero_pad_width);
        setSeriesAutoAssign(overview.active_id_series.auto_assign_enabled);
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load governance data."
      );
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void loadOverview();
  }, []);

  const handleSupervisorChange = async (
    teamId: string,
    supervisorUserId: string
  ) => {
    setErrorMessage(null);
    setStatusMessage(null);
    setSavingId(teamId);
    try {
      const updated = await assignTeamSupervisor(
        teamId,
        supervisorUserId || null
      );
      setData((prev) =>
        prev
          ? {
              ...prev,
              teams: prev.teams.map((t) => (t.id === updated.id ? updated : t)),
              students: prev.students.map((s) =>
                s.team_id === updated.id
                  ? {
                      ...s,
                      team_status: updated.status,
                      supervisor_user_id: updated.supervisor_user_id,
                      supervisor_name: updated.supervisor_name,
                    }
                  : s
              ),
            }
          : prev
      );
      setStatusMessage(
        `Updated supervisor assignment for "${updated.team_name}".`
      );
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to assign supervisor."
      );
    } finally {
      setSavingId(null);
    }
  };

  const handleSaveRegId = async (userId: string) => {
    setErrorMessage(null);
    setStatusMessage(null);
    setSavingId(userId);
    try {
      const updated = await updateStudentRegistrationId(
        userId,
        regIdDraft.trim() || null
      );
      setData((prev) =>
        prev
          ? {
              ...prev,
              students: prev.students.map((s) =>
                s.user_id === updated.user_id ? updated : s
              ),
            }
          : prev
      );
      setEditingStudentId(null);
      setRegIdDraft("");
      setStatusMessage(
        `Updated official Registration ID for ${updated.full_name}.`
      );
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to update Registration ID."
      );
    } finally {
      setSavingId(null);
    }
  };

  const handleSaveIdSeries = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMessage(null);
    setStatusMessage(null);
    setSavingSeries(true);
    try {
      const saved = await upsertCohortIdSeries({
        cohort: data?.active_fyp_tenure,
        prefix: seriesPrefix.trim().toUpperCase(),
        next_sequence: Number(seriesNextSeq),
        zero_pad_width: Number(seriesPadWidth),
        auto_assign_enabled: seriesAutoAssign,
      });
      setData((prev) => (prev ? { ...prev, active_id_series: saved } : prev));
      setSeriesPrefix(saved.prefix);
      setSeriesNextSeq(saved.next_sequence);
      setSeriesPadWidth(saved.zero_pad_width);
      setSeriesAutoAssign(saved.auto_assign_enabled);
      setStatusMessage(
        `Saved Cohort ID series for ${saved.cohort} (next ID: ${saved.next_preview}).`
      );
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to save Cohort ID series."
      );
    } finally {
      setSavingSeries(false);
    }
  };

  const handleAutoAssignId = async (userId: string) => {
    setErrorMessage(null);
    setStatusMessage(null);
    setSavingId(userId);
    try {
      const updated = await autoAssignStudentRegistrationId(userId);
      await loadOverview();
      setStatusMessage(
        `Auto-assigned Registration ID ${updated.registration_id ?? ""} to ${updated.full_name}.`
      );
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Failed to auto-assign Registration ID."
      );
    } finally {
      setSavingId(null);
    }
  };

  const filteredStudents = useMemo(() => {
    const all = data?.students ?? [];
    if (studentFilter === "unassigned") {
      return all.filter((s) => !s.team_id);
    }
    if (studentFilter === "pending_reg") {
      return all.filter((s) => !s.registration_id);
    }
    return all;
  }, [data?.students, studentFilter]);

  if (isLoading) {
    return (
      <section
        aria-label="Convener Allocation & Registration IDs"
        className="flex h-full min-h-0 w-full items-center justify-center bg-white p-[24px]"
      >
        <div className="flex items-center gap-[8px] text-[13px] text-[#4b5563]">
          <Loader2
            strokeWidth={1.5}
            className="h-[16px] w-[16px] animate-spin"
          />
          <span>Loading governance overview...</span>
        </div>
      </section>
    );
  }

  const canEdit = Boolean(data?.can_edit);
  const canManageIds = Boolean(
    data?.can_manage_ids ?? data?.active_role === "faculty_evaluator"
  );
  const activeTenure = data?.active_fyp_tenure ?? "Fall 2026";
  const liveNextPreview = `${seriesPrefix.trim().toUpperCase() || "PREFIX"}${
    seriesPadWidth > 0
      ? String(Math.max(1, Number(seriesNextSeq) || 1)).padStart(
          seriesPadWidth,
          "0"
        )
      : String(Math.max(1, Number(seriesNextSeq) || 1))
  }`;
  const unassignedCount = (data?.students ?? []).filter(
    (s) => !s.team_id
  ).length;
  const pendingRegCount = (data?.students ?? []).filter(
    (s) => !s.registration_id
  ).length;

  return (
    <section
      aria-label="Convener Allocation & Registration IDs"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1080px] flex-col gap-[20px]">
        <div className="flex flex-wrap items-start justify-between gap-[12px]">
          <div className="flex flex-col gap-[4px]">
            <p className="text-[12px] font-semibold text-[#0f766e]">
              {canEdit
                ? data?.active_role === "tenant_admin"
                  ? "Tenant Admin · Governance & Roster"
                  : "Convener · is_convener"
                : "Read-only · Non-Convener Evaluator"}
            </p>
            <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827]">
              Convener Allocation &amp; Registration IDs
            </h1>
            <p className="text-[13px] text-[#4b5563]">
              Inspect workspace teams and individual students separately, assign
              supervisors, and manage workspace-unique Registration IDs.
            </p>
          </div>

          {/* Separate Teams vs. Students Tab Switcher */}
          <div
            role="tablist"
            aria-label="Governance roster tabs"
            className="flex items-center gap-[6px]"
          >
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "teams"}
              onClick={() => setActiveTab("teams")}
              className={`h-[34px] rounded-[6px] px-[12px] text-[12px] font-semibold tabular-nums transition ${
                activeTab === "teams"
                  ? "bg-[#111827] text-white"
                  : "border border-[#e5e7eb] bg-white text-[#4b5563] hover:text-[#111827]"
              }`}
            >
              Teams ({data?.teams.length ?? 0})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={activeTab === "students"}
              onClick={() => setActiveTab("students")}
              className={`h-[34px] rounded-[6px] px-[12px] text-[12px] font-semibold tabular-nums transition ${
                activeTab === "students"
                  ? "bg-[#111827] text-white"
                  : "border border-[#e5e7eb] bg-white text-[#4b5563] hover:text-[#111827]"
              }`}
            >
              Students ({data?.students.length ?? 0})
            </button>
          </div>
        </div>

        <div className="flex items-start gap-[10px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#0f766e]">
          <Info
            strokeWidth={1.5}
            className="mt-[1px] h-[15px] w-[15px] shrink-0"
          />
          <span>
            {!canEdit
              ? "Read-only view: your Faculty Evaluator account does not have the is_convener capability enabled for supervisor allocation; you can manage Cohort ID Series and Student Registration IDs."
              : canManageIds
                ? "Faculty Evaluators manage Cohort ID Series and Student Registration IDs. Convener Evaluators and Tenant Admins assign team supervisors."
                : "Tenant Admins assign supervisors and configure FYP tenure. Student Registration IDs and Cohort ID Series are managed by Faculty Evaluators (read-only here)."}
          </span>
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-[8px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[12px] py-[10px] text-[12px] text-[#991b1b]"
          >
            <AlertCircle
              strokeWidth={1.5}
              className="mt-[1px] h-[15px] w-[15px] shrink-0"
            />
            <span>{errorMessage}</span>
          </div>
        )}

        {statusMessage && (
          <div
            role="status"
            className="flex items-center gap-[8px] rounded-[6px] bg-[#ecfdf5] px-[12px] py-[10px] text-[12px] font-medium text-[#065f46]"
          >
            <CheckCircle2 strokeWidth={1.5} className="h-[15px] w-[15px]" />
            <span>{statusMessage}</span>
          </div>
        )}

        {/* TAB 1: Teams Table */}
        {activeTab === "teams" && (
          <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
            <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
              <h2 className="text-[14px] font-semibold text-[#111827]">
                Team-to-Supervisor assignment
              </h2>
              <p className="text-[12px] text-[#4b5563]">
                Assign a supervisor to unlock proposal uploads for an eligible
                team.
              </p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-[12px]">
                <thead>
                  <tr className="h-[38px] border-b border-[#e5e7eb] bg-[#fafafa] text-[11px] font-semibold text-[#4b5563]">
                    <th className="px-[16px]">Team name</th>
                    <th className="px-[12px]">Lead</th>
                    <th className="px-[12px]">Cohort</th>
                    <th className="px-[12px]">Members</th>
                    <th className="px-[12px]">Join code</th>
                    <th className="px-[12px]">Lifecycle status</th>
                    <th className="px-[16px]">Supervisor</th>
                  </tr>
                </thead>
                <tbody>
                  {(data?.teams ?? []).length === 0 ? (
                    <tr>
                      <td
                        colSpan={7}
                        className="px-[16px] py-[20px] text-center text-[#4b5563]"
                      >
                        No student teams created in this workspace yet.
                      </td>
                    </tr>
                  ) : (
                    (data?.teams ?? []).map((team) => (
                      <tr
                        key={team.id}
                        className="h-[48px] border-b border-[#e5e7eb] last:border-b-0"
                      >
                        <td className="px-[16px] font-semibold text-[#111827]">
                          <div className="flex items-center gap-[6px]">
                            {team.group_label && (
                              <span className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[6px] py-[1px] text-[10px] font-semibold tabular-nums text-[#4b5563]">
                                {team.group_label}
                              </span>
                            )}
                            <span>{team.team_name}</span>
                          </div>
                        </td>
                        <td className="px-[12px] text-[#4b5563]">
                          {team.lead_name ?? "—"}
                        </td>
                        <td className="px-[12px] text-[#4b5563]">
                          {team.cohort}
                        </td>
                        <td className="px-[12px] tabular-nums text-[#111827]">
                          {team.member_count} / {team.max_team_size}
                        </td>
                        <td className="px-[12px]">
                          <span className="font-mono text-[11px] text-[#111827] tabular-nums">
                            {team.join_code}
                          </span>
                          {!team.join_code_enabled && (
                            <span className="ml-[6px] rounded-[4px] bg-[#f3f4f6] px-[5px] py-[1px] text-[10px] text-[#4b5563]">
                              Off
                            </span>
                          )}
                        </td>
                        <td className="px-[12px]">
                          <span className="rounded-[4px] bg-[#f3f4f6] px-[7px] py-[2px] text-[11px] font-medium text-[#111827]">
                            {team.status.replace("_", " ")}
                          </span>
                        </td>
                        <td className="px-[16px]">
                          {canEdit ? (
                            <select
                              aria-label={`Supervisor for ${team.team_name}`}
                              disabled={savingId === team.id}
                              value={team.supervisor_user_id ?? ""}
                              onChange={(e) =>
                                void handleSupervisorChange(
                                  team.id,
                                  e.target.value
                                )
                              }
                              className="h-[32px] rounded-[6px] border border-[#e5e7eb] bg-white px-[8px] text-[12px] text-[#111827] focus:border-[#2563eb] focus:outline-none"
                            >
                              <option value="">Not assigned</option>
                              {(data?.supervisors ?? []).map((sup) => (
                                <option key={sup.user_id} value={sup.user_id}>
                                  {sup.full_name}
                                </option>
                              ))}
                            </select>
                          ) : (
                            <span className="text-[#4b5563]">
                              {team.supervisor_name ?? "Not assigned"}
                            </span>
                          )}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* TAB 2: Individual Students Table */}
        {activeTab === "students" && (
          <div className="flex flex-col gap-[16px]">
            {/* Cohort ID Series Configuration Bar */}
            <form
              onSubmit={handleSaveIdSeries}
              data-testid="cohort-id-series-form"
              className="rounded-[8px] border border-[#e5e7eb] bg-white px-[16px] py-[14px]"
            >
              <div className="flex flex-wrap items-center justify-between gap-[8px] border-b border-[#e5e7eb] pb-[10px]">
                <div>
                  <h2 className="text-[13px] font-semibold text-[#111827]">
                    Cohort ID Series · {activeTenure}
                  </h2>
                  <p className="text-[11px] text-[#4b5563]">
                    {canManageIds
                      ? "Configure prefix and sequence pattern for automatic and manual student ID allocation."
                      : "Read-only for Tenant Admin. Faculty Evaluators manage Cohort ID Series."}
                  </p>
                </div>
                <span className="rounded-[4px] border border-[#99f6e4] bg-[#f0fdfa] px-[8px] py-[2px] font-mono text-[11px] font-semibold tabular-nums text-[#0f766e]">
                  Next: {liveNextPreview}
                </span>
              </div>
              <div className="mt-[10px] grid grid-cols-1 gap-[10px] sm:grid-cols-5 sm:items-end">
                <div className="flex flex-col gap-[4px] sm:col-span-2">
                  <label
                    htmlFor="id-series-prefix"
                    className="text-[11px] font-medium text-[#111827]"
                  >
                    Prefix
                  </label>
                  <input
                    id="id-series-prefix"
                    type="text"
                    disabled={!canManageIds || savingSeries}
                    value={seriesPrefix}
                    onChange={(e) => setSeriesPrefix(e.target.value.toUpperCase())}
                    placeholder="FYPCS-F26-RG"
                    className="h-[32px] rounded-[6px] border border-[#e5e7eb] px-[8px] font-mono text-[12px] text-[#111827] focus:border-[#2563eb] focus:outline-none disabled:bg-[#fafafa] disabled:text-[#4b5563]"
                  />
                </div>
                <div className="flex flex-col gap-[4px]">
                  <label
                    htmlFor="id-series-next-seq"
                    className="text-[11px] font-medium text-[#111827]"
                  >
                    Next sequence
                  </label>
                  <input
                    id="id-series-next-seq"
                    type="number"
                    min={1}
                    max={999999}
                    disabled={!canManageIds || savingSeries}
                    value={seriesNextSeq}
                    onChange={(e) => setSeriesNextSeq(Number(e.target.value))}
                    className="h-[32px] rounded-[6px] border border-[#e5e7eb] px-[8px] tabular-nums text-[12px] text-[#111827] focus:border-[#2563eb] focus:outline-none disabled:bg-[#fafafa] disabled:text-[#4b5563]"
                  />
                </div>
                <div className="flex flex-col gap-[4px]">
                  <label
                    htmlFor="id-series-pad"
                    className="text-[11px] font-medium text-[#111827]"
                  >
                    Zero-pad
                  </label>
                  <select
                    id="id-series-pad"
                    disabled={!canManageIds || savingSeries}
                    value={seriesPadWidth}
                    onChange={(e) => setSeriesPadWidth(Number(e.target.value))}
                    className="h-[32px] rounded-[6px] border border-[#e5e7eb] bg-white px-[8px] tabular-nums text-[12px] text-[#111827] focus:border-[#2563eb] focus:outline-none disabled:bg-[#fafafa] disabled:text-[#4b5563]"
                  >
                    {[0, 2, 3, 4, 5, 6].map((w) => (
                      <option key={w} value={w}>
                        {w === 0 ? "None" : `${w} digits`}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex items-center justify-between gap-[8px]">
                  <label className="inline-flex items-center gap-[6px] text-[11px] font-medium text-[#111827]">
                    <input
                      type="checkbox"
                      disabled={!canManageIds || savingSeries}
                      checked={seriesAutoAssign}
                      onChange={(e) => setSeriesAutoAssign(e.target.checked)}
                      className="h-[14px] w-[14px] rounded border-[#e5e7eb]"
                    />
                    Auto
                  </label>
                  {canManageIds && (
                    <button
                      type="submit"
                      disabled={savingSeries}
                      className="inline-flex h-[32px] items-center rounded-[6px] bg-[#2563eb] px-[10px] text-[11px] font-semibold text-white hover:bg-[#1d4ed8] disabled:opacity-50"
                    >
                      {savingSeries ? "Saving..." : "Save Series"}
                    </button>
                  )}
                </div>
              </div>
            </form>

            <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
            <div className="flex flex-wrap items-center justify-between gap-[10px] border-b border-[#e5e7eb] px-[16px] py-[12px]">
              <div>
                <h2 className="text-[14px] font-semibold text-[#111827]">
                  Individual Student Directory &amp; Official Registration IDs
                </h2>
                <p className="text-[12px] text-[#4b5563]">
                  Inspect all students including teamless students, assigned
                  supervisors, and workspace-unique Registration IDs.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-[6px]">
                {(
                  [
                    {
                      id: "all",
                      label: `All (${data?.students.length ?? 0})`,
                    },
                    {
                      id: "unassigned",
                      label: `Unassigned (${unassignedCount})`,
                    },
                    {
                      id: "pending_reg",
                      label: `Pending ID (${pendingRegCount})`,
                    },
                  ] as const
                ).map((chip) => (
                  <button
                    key={chip.id}
                    type="button"
                    onClick={() => setStudentFilter(chip.id)}
                    className={`h-[28px] rounded-[6px] px-[9px] text-[11px] font-medium tabular-nums transition ${
                      studentFilter === chip.id
                        ? "border border-[#99f6e4] bg-[#f0fdfa] text-[#0f766e]"
                        : "border border-[#e5e7eb] bg-white text-[#4b5563] hover:text-[#111827]"
                    }`}
                  >
                    {chip.label}
                  </button>
                ))}
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-[12px]">
                <thead>
                  <tr className="h-[38px] border-b border-[#e5e7eb] bg-[#fafafa] text-[11px] font-semibold text-[#4b5563]">
                    <th className="px-[16px]">Student</th>
                    <th className="px-[12px]">Team</th>
                    <th className="px-[12px]">Supervisor</th>
                    <th className="px-[12px]">Official Registration ID</th>
                    {canManageIds && (
                      <th className="px-[16px] text-right">Action</th>
                    )}
                  </tr>
                </thead>
                <tbody>
                  {filteredStudents.length === 0 ? (
                    <tr>
                      <td
                        colSpan={canManageIds ? 5 : 4}
                        className="px-[16px] py-[20px] text-center text-[#4b5563]"
                      >
                        No students match this filter.
                      </td>
                    </tr>
                  ) : (
                    filteredStudents.map((stu) => {
                      const isEditing = editingStudentId === stu.user_id;
                      return (
                        <tr
                          key={stu.user_id}
                          className="h-[52px] border-b border-[#e5e7eb] last:border-b-0"
                        >
                          <td className="px-[16px]">
                            <p className="font-semibold text-[#111827]">
                              {stu.full_name}
                            </p>
                            <p className="text-[11px] text-[#4b5563]">
                              {stu.email}
                            </p>
                          </td>
                          <td className="px-[12px]">
                            {stu.team_name ? (
                              <span className="text-[#111827]">
                                {stu.team_group_label && (
                                  <span className="mr-[5px] rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[5px] py-[1px] text-[10px] font-semibold tabular-nums text-[#4b5563]">
                                    {stu.team_group_label}
                                  </span>
                                )}
                                {stu.team_name}
                                {stu.role_in_team ? (
                                  <span className="ml-[5px] text-[11px] capitalize text-[#4b5563]">
                                    ({stu.role_in_team})
                                  </span>
                                ) : null}
                              </span>
                            ) : (
                              <span className="rounded-[4px] bg-[#f3f4f6] px-[7px] py-[2px] text-[11px] font-medium text-[#4b5563]">
                                Unassigned
                              </span>
                            )}
                          </td>
                          <td className="px-[12px] text-[#4b5563]">
                            {stu.supervisor_name ?? "—"}
                          </td>
                          <td className="px-[12px]">
                            {isEditing ? (
                              <input
                                type="text"
                                aria-label={`Registration ID for ${stu.full_name}`}
                                value={regIdDraft}
                                onChange={(e) => setRegIdDraft(e.target.value)}
                                placeholder="FYPCS-F26-RG280"
                                className="h-[30px] w-[160px] rounded-[6px] border border-[#2563eb] px-[8px] font-mono text-[11px] text-[#111827] focus:outline-none"
                              />
                            ) : stu.registration_id ? (
                              <span className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[7px] py-[2px] font-mono text-[11px] text-[#111827] tabular-nums">
                                {stu.registration_id}
                              </span>
                            ) : (
                              <span className="rounded-[4px] bg-[#fffbeb] px-[7px] py-[2px] text-[11px] font-medium text-[#92400e]">
                                Pending Registration ID
                              </span>
                            )}
                          </td>
                          {canManageIds && (
                            <td className="px-[16px] text-right">
                              {isEditing ? (
                                <div className="inline-flex items-center gap-[6px]">
                                  <button
                                    type="button"
                                    disabled={savingId === stu.user_id}
                                    onClick={() =>
                                      void handleSaveRegId(stu.user_id)
                                    }
                                    className="rounded-[6px] bg-[#2563eb] px-[10px] py-[4px] text-[11px] font-semibold text-white hover:bg-[#1d4ed8]"
                                  >
                                    Save
                                  </button>
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setEditingStudentId(null);
                                      setRegIdDraft("");
                                    }}
                                    className="rounded-[6px] border border-[#e5e7eb] px-[8px] py-[4px] text-[11px] text-[#4b5563] hover:bg-[#fafafa]"
                                  >
                                    Cancel
                                  </button>
                                </div>
                              ) : (
                                <div className="inline-flex items-center gap-[6px]">
                                  {!stu.registration_id &&
                                    data?.active_id_series && (
                                      <button
                                        type="button"
                                        disabled={savingId === stu.user_id}
                                        onClick={() =>
                                          void handleAutoAssignId(stu.user_id)
                                        }
                                        className="rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[8px] py-[4px] text-[11px] font-medium text-[#0f766e] hover:bg-[#ccfbf1]"
                                      >
                                        Auto-Assign
                                      </button>
                                    )}
                                  <button
                                    type="button"
                                    onClick={() => {
                                      setEditingStudentId(stu.user_id);
                                      setRegIdDraft(stu.registration_id ?? "");
                                    }}
                                    className="rounded-[6px] border border-[#e5e7eb] px-[10px] py-[4px] text-[11px] font-medium text-[#111827] hover:bg-[#fafafa]"
                                  >
                                    {stu.registration_id
                                      ? "Edit ID"
                                      : "Assign ID"}
                                  </button>
                                </div>
                              )}
                            </td>
                          )}
                        </tr>
                      );
                    })
                  )}
                </tbody>
              </table>
            </div>
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
