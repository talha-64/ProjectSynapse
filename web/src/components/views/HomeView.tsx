import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  Check,
  CheckCircle2,
  Copy,
  FileText,
  KeyRound,
  Lock,
  RefreshCw,
  ShieldCheck,
  Unlock,
  UserPlus,
  Users,
} from "lucide-react";
import {
  createStudentTeam,
  getSupervisorAssignedRoster,
  joinTeamByCode,
  rotateTeamJoinCode,
  toggleTeamJoinCode,
} from "../../api/teams";
import type {
  AssignedRoster,
  MyTeamOverview,
  WorkspaceRole,
} from "../../types/auth";
import type { WorkspaceRouteId } from "../../types/navigation";
import type { ProposalSummary } from "../../types/proposal";

interface HomeViewProps {
  workspaceName: string;
  activeRole: WorkspaceRole | null;
  isConvener: boolean;
  proposals: ProposalSummary[];
  teamOverview: MyTeamOverview | null;
  onRefreshTeam: () => Promise<void>;
  onNavigateRoute: (route: WorkspaceRouteId) => void;
}

const TEAM_STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  forming: { label: "Forming", cls: "bg-[#f3f4f6] text-[#4b5563]" },
  awaiting_supervisor: {
    label: "Awaiting supervisor",
    cls: "bg-[#fffbeb] text-[#92400e]",
  },
  active: { label: "Active", cls: "bg-[#ecfdf5] text-[#065f46]" },
  archived: { label: "Archived", cls: "bg-[#f3f4f6] text-[#4b5563]" },
};

export function HomeView({
  workspaceName,
  activeRole,
  isConvener,
  proposals,
  teamOverview,
  onRefreshTeam,
  onNavigateRoute,
}: HomeViewProps) {
  const [teamName, setTeamName] = useState("");
  const [cohort, setCohort] = useState("Fall 2026");
  const [joinCodeInput, setJoinCodeInput] = useState("");
  const [copiedCode, setCopiedCode] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  // Supervisor assigned roster state
  const [assignedRoster, setAssignedRoster] = useState<AssignedRoster | null>(
    null
  );
  const [supervisorTab, setSupervisorTab] = useState<"teams" | "students">(
    "teams"
  );
  const [isLoadingAssigned, setIsLoadingAssigned] = useState(false);

  useEffect(() => {
    if (activeRole !== "supervisor") {
      setAssignedRoster(null);
      return;
    }
    let cancelled = false;
    setIsLoadingAssigned(true);
    getSupervisorAssignedRoster()
      .then((data) => {
        if (!cancelled) setAssignedRoster(data);
      })
      .catch(() => {
        if (!cancelled) setAssignedRoster({ teams: [], students: [] });
      })
      .finally(() => {
        if (!cancelled) setIsLoadingAssigned(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeRole]);

  const handleCreateTeam = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!teamName.trim()) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setBusy(true);
    try {
      await createStudentTeam({
        team_name: teamName.trim(),
        cohort: cohort.trim() || "Fall 2026",
      });
      setTeamName("");
      await onRefreshTeam();
      setStatusMessage("Team created with a workspace join code.");
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to create team."
      );
    } finally {
      setBusy(false);
    }
  };

  const handleJoinByCode = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!joinCodeInput.trim()) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setBusy(true);
    try {
      const joined = await joinTeamByCode(joinCodeInput.trim());
      setJoinCodeInput("");
      await onRefreshTeam();
      setStatusMessage(`Joined team "${joined.team_name}".`);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to join team."
      );
    } finally {
      setBusy(false);
    }
  };

  const handleCopyCode = async (code: string) => {
    try {
      await navigator.clipboard.writeText(code);
    } catch {
      // Clipboard API may be unavailable in non-HTTPS test environments
    }
    setCopiedCode(true);
    setTimeout(() => setCopiedCode(false), 1800);
  };

  const handleRotateCode = async () => {
    if (!teamOverview?.team) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setBusy(true);
    try {
      const updated = await rotateTeamJoinCode(teamOverview.team.id);
      await onRefreshTeam();
      setStatusMessage(`Join code rotated to ${updated.join_code}.`);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to rotate join code."
      );
    } finally {
      setBusy(false);
    }
  };

  const handleToggleCode = async () => {
    if (!teamOverview?.team) return;
    setErrorMessage(null);
    setStatusMessage(null);
    setBusy(true);
    try {
      const nextEnabled = !teamOverview.team.join_code_enabled;
      await toggleTeamJoinCode(teamOverview.team.id, nextEnabled);
      await onRefreshTeam();
      setStatusMessage(
        nextEnabled
          ? "Team join code enabled for new teammates."
          : "Team join code disabled."
      );
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to update join code state."
      );
    } finally {
      setBusy(false);
    }
  };

  if (activeRole === "student_submitter") {
    const team = teamOverview?.team ?? null;
    const statusBadge = team
      ? TEAM_STATUS_BADGE[team.status] ?? TEAM_STATUS_BADGE.forming
      : null;
    const latestProposal = proposals[0] ?? null;

    return (
      <section
        aria-label="Student Home"
        className="flex h-full min-h-0 w-full flex-col overflow-y-auto bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
      >
        <div className="mx-auto flex w-full max-w-[1040px] flex-col gap-[20px]">
          <div className="flex flex-wrap items-start justify-between gap-[12px]">
            <div className="flex flex-col gap-[4px]">
              <p className="text-[12px] font-semibold text-[#0f766e]">
                {workspaceName}
              </p>
              <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827]">
                Proposal overview
              </h1>
            </div>
            <button
              type="button"
              onClick={() => onNavigateRoute("proposals")}
              className="inline-flex h-[34px] items-center gap-[6px] rounded-[6px] bg-[#2563eb] px-[12px] text-[12px] font-semibold text-white transition hover:bg-[#1d4ed8]"
            >
              <span>Open DNA Inspector</span>
            </button>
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
              className="flex items-center gap-[8px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[10px] text-[12px] font-medium text-[#0f766e]"
            >
              <CheckCircle2 strokeWidth={1.5} className="h-[15px] w-[15px]" />
              <span>{statusMessage}</span>
            </div>
          )}

          {/* Team & Roster Card */}
          <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[20px]">
            <div className="flex flex-wrap items-center justify-between gap-[8px]">
              <div className="flex items-center gap-[8px]">
                <Users
                  strokeWidth={1.5}
                  className="h-[16px] w-[16px] text-[#111827]"
                />
                <h2 className="text-[15px] font-semibold text-[#111827]">
                  Team &amp; Roster
                </h2>
              </div>
              {statusBadge && (
                <span
                  className={`rounded-[4px] px-[8px] py-[2px] text-[11px] font-semibold ${statusBadge.cls}`}
                >
                  {statusBadge.label}
                </span>
              )}
            </div>

            {team ? (
              <div className="mt-[14px] flex flex-col gap-[16px]">
                <div className="grid grid-cols-1 gap-[12px] rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[12px] sm:grid-cols-3">
                  <div>
                    <p className="text-[11px] text-[#4b5563]">Team</p>
                    <p className="mt-0.5 text-[13px] font-semibold text-[#111827]">
                      {team.team_name}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-[#4b5563]">Cohort</p>
                    <p className="mt-0.5 text-[13px] font-semibold text-[#111827]">
                      Cohort · {team.cohort}
                    </p>
                  </div>
                  <div>
                    <p className="text-[11px] text-[#4b5563]">
                      {team.supervisor_name
                        ? "Supervisor assigned"
                        : "Supervisor"}
                    </p>
                    <p
                      className={`mt-0.5 text-[13px] font-semibold ${
                        team.supervisor_name
                          ? "text-[#065f46]"
                          : "text-[#92400e]"
                      }`}
                    >
                      {team.supervisor_name ?? "Not assigned"}
                    </p>
                  </div>
                </div>

                {/* Team Join Code Panel */}
                <div className="flex flex-col gap-[10px] rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[14px] sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex flex-col gap-[3px]">
                    <div className="flex items-center gap-[6px]">
                      <KeyRound
                        strokeWidth={1.5}
                        className="h-[14px] w-[14px] text-[#0f766e]"
                      />
                      <span className="text-[12px] font-semibold text-[#111827]">
                        Team Join Code
                      </span>
                      <span
                        className={`rounded-[4px] px-[6px] py-[1px] text-[10px] font-semibold ${
                          team.join_code_enabled
                            ? "border border-[#99f6e4] bg-[#f0fdfa] text-[#0f766e]"
                            : "bg-[#f3f4f6] text-[#4b5563]"
                        }`}
                      >
                        {team.join_code_enabled ? "Active" : "Disabled"}
                      </span>
                    </div>
                    <p className="text-[11px] text-[#4b5563]">
                      Share this code with teammates in {workspaceName} so they
                      can join directly (max {team.max_team_size} members).
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-[8px]">
                    <code
                      data-testid="team-join-code"
                      className="rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] py-[6px] font-mono text-[13px] font-semibold tracking-[0.06em] text-[#111827] tabular-nums"
                    >
                      {team.join_code}
                    </code>
                    <button
                      type="button"
                      onClick={() => void handleCopyCode(team.join_code)}
                      className="inline-flex h-[32px] items-center gap-[5px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#111827] transition hover:bg-[#f3f4f6]"
                    >
                      {copiedCode ? (
                        <Check strokeWidth={1.5} className="h-[13px] w-[13px] text-[#0f766e]" />
                      ) : (
                        <Copy strokeWidth={1.5} className="h-[13px] w-[13px]" />
                      )}
                      <span>{copiedCode ? "Copied" : "Copy code"}</span>
                    </button>
                    {team.is_lead && (
                      <>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void handleRotateCode()}
                          className="inline-flex h-[32px] items-center gap-[5px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#111827] transition hover:bg-[#f3f4f6] disabled:opacity-50"
                        >
                          <RefreshCw
                            strokeWidth={1.5}
                            className="h-[13px] w-[13px]"
                          />
                          <span>Regenerate</span>
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void handleToggleCode()}
                          className="inline-flex h-[32px] items-center gap-[5px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[12px] font-medium text-[#4b5563] transition hover:bg-[#f3f4f6] hover:text-[#111827] disabled:opacity-50"
                        >
                          {team.join_code_enabled ? (
                            <>
                              <Lock
                                strokeWidth={1.5}
                                className="h-[13px] w-[13px]"
                              />
                              <span>Disable</span>
                            </>
                          ) : (
                            <>
                              <Unlock
                                strokeWidth={1.5}
                                className="h-[13px] w-[13px]"
                              />
                              <span>Enable</span>
                            </>
                          )}
                        </button>
                      </>
                    )}
                  </div>
                </div>

                <div>
                  <p className="mb-[8px] text-[12px] font-semibold text-[#111827] tabular-nums">
                    Members · {team.accepted_member_count} /{" "}
                    {team.max_team_size}
                  </p>
                  <ul className="divide-y divide-[#e5e7eb] rounded-[6px] border border-[#e5e7eb]">
                    {team.members.map((member) => (
                      <li
                        key={member.id}
                        className="flex flex-wrap items-center justify-between gap-[8px] px-[12px] py-[10px] text-[12px]"
                      >
                        <div className="flex flex-col">
                          <span className="font-medium text-[#111827]">
                            {member.full_name || member.email}
                            {member.is_current_user ? " (you)" : ""}
                          </span>
                          <span className="text-[11px] text-[#4b5563]">
                            {member.email} ·{" "}
                            {member.role_in_team === "lead" ? "Lead" : "Member"}
                          </span>
                        </div>
                        <div className="flex items-center gap-[8px]">
                          {member.registration_id ? (
                            <span className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[7px] py-[2px] font-mono text-[11px] text-[#111827] tabular-nums">
                              {member.registration_id}
                            </span>
                          ) : (
                            <span className="rounded-[4px] bg-[#fffbeb] px-[7px] py-[2px] text-[11px] font-medium text-[#92400e]">
                              Pending Registration ID
                            </span>
                          )}
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="space-y-[2px] text-[11px] text-[#4b5563]">
                  <p>
                    Teams stay Forming until they reach the workspace minimum (
                    {team.min_team_size}). Joining closes at the maximum (
                    {team.max_team_size}).
                  </p>
                  <p>Students can join only one active team per workspace.</p>
                </div>
              </div>
            ) : (
              <div className="mt-[14px] grid grid-cols-1 gap-[16px] lg:grid-cols-2">
                {/* Join Team by Code Form */}
                <form
                  onSubmit={handleJoinByCode}
                  className="flex flex-col justify-between gap-[12px] rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]"
                >
                  <div className="flex flex-col gap-[4px]">
                    <div className="flex items-center gap-[6px]">
                      <KeyRound
                        strokeWidth={1.5}
                        className="h-[15px] w-[15px] text-[#0f766e]"
                      />
                      <h3 className="text-[13px] font-semibold text-[#111827]">
                        Join Team by Code
                      </h3>
                    </div>
                    <p className="text-[12px] text-[#4b5563]">
                      Enter the join code shared by your team lead to join their
                      workspace team immediately.
                    </p>
                  </div>
                  <div className="flex flex-col gap-[8px] sm:flex-row sm:items-end">
                    <div className="flex flex-1 flex-col gap-[4px]">
                      <label
                        htmlFor="join-team-code"
                        className="text-[12px] font-medium text-[#111827]"
                      >
                        Team join code
                      </label>
                      <input
                        id="join-team-code"
                        type="text"
                        required
                        value={joinCodeInput}
                        onChange={(e) => setJoinCodeInput(e.target.value)}
                        placeholder="SYNA-2026"
                        className="h-[36px] w-full rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] font-mono text-[12px] uppercase text-[#111827] placeholder:text-[#9ca3af] focus:border-[#2563eb] focus:outline-none"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={busy}
                      className="inline-flex h-[36px] items-center justify-center rounded-[6px] bg-[#2563eb] px-[14px] text-[12px] font-semibold text-white transition hover:bg-[#1d4ed8] disabled:opacity-50"
                    >
                      Join Team
                    </button>
                  </div>
                </form>

                {/* Create Team Form */}
                <form
                  onSubmit={handleCreateTeam}
                  className="flex flex-col justify-between gap-[12px] rounded-[6px] border border-[#e5e7eb] bg-white p-[16px]"
                >
                  <div className="flex flex-col gap-[4px]">
                    <h3 className="text-[13px] font-semibold text-[#111827]">
                      Create a new team
                    </h3>
                    <p className="text-[12px] text-[#4b5563]">
                      Start a team as Lead and share your generated join code
                      with teammates.
                    </p>
                  </div>
                  <div className="grid grid-cols-1 gap-[8px] sm:grid-cols-3 sm:items-end">
                    <div className="flex flex-col gap-[4px]">
                      <label
                        htmlFor="create-team-name"
                        className="text-[12px] font-medium text-[#111827]"
                      >
                        Team name
                      </label>
                      <input
                        id="create-team-name"
                        type="text"
                        required
                        value={teamName}
                        onChange={(e) => setTeamName(e.target.value)}
                        placeholder="Project Synapse"
                        className="h-[36px] rounded-[6px] border border-[#e5e7eb] px-[10px] text-[12px] text-[#111827] focus:border-[#2563eb] focus:outline-none"
                      />
                    </div>
                    <div className="flex flex-col gap-[4px]">
                      <label
                        htmlFor="create-team-cohort"
                        className="text-[12px] font-medium text-[#111827]"
                      >
                        Cohort
                      </label>
                      <input
                        id="create-team-cohort"
                        type="text"
                        required
                        value={cohort}
                        onChange={(e) => setCohort(e.target.value)}
                        className="h-[36px] rounded-[6px] border border-[#e5e7eb] px-[10px] text-[12px] text-[#111827] focus:border-[#2563eb] focus:outline-none"
                      />
                    </div>
                    <button
                      type="submit"
                      disabled={busy}
                      className="inline-flex h-[36px] items-center justify-center rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] px-[12px] text-[12px] font-semibold text-[#111827] hover:bg-[#f3f4f6] disabled:opacity-50"
                    >
                      Create Team
                    </button>
                  </div>
                </form>
              </div>
            )}
          </div>

          {/* Active Proposal Status Summary */}
          <div className="rounded-[8px] border border-[#e5e7eb] bg-white p-[20px]">
            <div className="flex items-center justify-between">
              <h2 className="text-[15px] font-semibold text-[#111827]">
                Active proposal status
              </h2>
              <button
                type="button"
                onClick={() => onNavigateRoute("proposals")}
                className="text-[12px] font-semibold text-[#2563eb] hover:underline"
              >
                Go to Proposals
              </button>
            </div>
            {latestProposal ? (
              <div className="mt-[10px] flex flex-wrap items-center justify-between gap-[8px] text-[13px]">
                <div>
                  <p className="font-semibold text-[#111827]">
                    {latestProposal.title || latestProposal.original_filename}
                  </p>
                  <p className="text-[12px] text-[#4b5563]">
                    {[
                      latestProposal.uploaded_by_name
                        ? `Uploaded by ${latestProposal.uploaded_by_name}`
                        : null,
                      latestProposal.team_name,
                      `Status: ${latestProposal.status}`,
                    ]
                      .filter(Boolean)
                      .join(" · ")}{" "}
                    · SHA-256:{" "}
                    <span className="font-mono">
                      {latestProposal.sha256_hash.slice(0, 12)}...
                    </span>
                  </p>
                </div>
                <span className="inline-flex items-center gap-[5px] rounded-[4px] bg-[#ecfdf5] px-[8px] py-[3px] text-[11px] font-semibold text-[#065f46]">
                  <CheckCircle2 strokeWidth={1.5} className="h-[13px] w-[13px]" />
                  <span>DNA Extracted</span>
                </span>
              </div>
            ) : (
              <p className="mt-[8px] text-[12px] text-[#4b5563]">
                No proposal uploaded yet.{" "}
                {team?.supervisor_user_id
                  ? "Your supervisor is assigned — upload your team's PDF or DOCX in Proposals."
                  : team?.upload_unlocked
                    ? "Test mode: supervisor gate bypassed — upload your team's PDF or DOCX in Proposals."
                    : "Upload unlocks once a supervisor is assigned by the FYP Convener or Tenant Admin."}
              </p>
            )}
          </div>
        </div>
      </section>
    );
  }

  // Staff / Supervisor / Evaluator / Admin Home Dashboard
  return (
    <section
      aria-label="Workspace Home"
      className="flex h-full min-h-0 w-full flex-col overflow-y-auto bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1040px] flex-col gap-[20px]">
        <div className="flex flex-col gap-[4px]">
          <p className="text-[12px] font-semibold text-[#0f766e]">
            {workspaceName}
          </p>
          <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827]">
            Workspace Home
          </h1>
          <p className="text-[13px] text-[#4b5563]">
            Quick access to proposals, team rosters, governance allocation, and
            tenant controls for your assigned role.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-[14px] sm:grid-cols-3">
          <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
            <div className="flex items-center gap-[8px] text-[12px] font-semibold text-[#4b5563]">
              <FileText strokeWidth={1.5} className="h-[15px] w-[15px]" />
              <span>Visible Proposals</span>
            </div>
            <p className="mt-[8px] text-[24px] font-semibold text-[#111827] tabular-nums">
              {proposals.length}
            </p>
            <button
              type="button"
              onClick={() => onNavigateRoute("proposals")}
              className="mt-[10px] text-[12px] font-semibold text-[#2563eb] hover:underline"
            >
              Inspect Proposals →
            </button>
          </div>

          {(activeRole === "faculty_evaluator" ||
            activeRole === "tenant_admin") && (
            <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
              <div className="flex items-center gap-[8px] text-[12px] font-semibold text-[#4b5563]">
                <ShieldCheck strokeWidth={1.5} className="h-[15px] w-[15px]" />
                <span>Governance &amp; Roster</span>
              </div>
              <p className="mt-[8px] text-[13px] font-medium text-[#111827]">
                {activeRole === "tenant_admin" || isConvener
                  ? "Editable (Convener / Admin)"
                  : "Read-only Teams & Students"}
              </p>
              <button
                type="button"
                onClick={() => onNavigateRoute("governance")}
                className="mt-[10px] text-[12px] font-semibold text-[#2563eb] hover:underline"
              >
                Open Governance →
              </button>
            </div>
          )}

          {activeRole === "tenant_admin" && (
            <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
              <div className="flex items-center gap-[8px] text-[12px] font-semibold text-[#4b5563]">
                <UserPlus strokeWidth={1.5} className="h-[15px] w-[15px]" />
                <span>Staff Provisioning</span>
              </div>
              <p className="mt-[8px] text-[13px] font-medium text-[#111827]">
                Provision Supervisors &amp; Evaluators
              </p>
              <button
                type="button"
                onClick={() => onNavigateRoute("staff-provisioning")}
                className="mt-[10px] text-[12px] font-semibold text-[#2563eb] hover:underline"
              >
                Manage Staff →
              </button>
            </div>
          )}

          {activeRole === "supervisor" && (
            <div className="rounded-[8px] border border-[#e5e7eb] bg-[#fafafa] p-[16px]">
              <div className="flex items-center gap-[8px] text-[12px] font-semibold text-[#4b5563]">
                <Users strokeWidth={1.5} className="h-[15px] w-[15px]" />
                <span>Assigned Teams</span>
              </div>
              <p className="mt-[8px] text-[24px] font-semibold text-[#111827] tabular-nums">
                {assignedRoster?.teams.length ?? 0}
              </p>
              <p className="mt-[4px] text-[12px] text-[#4b5563] tabular-nums">
                {assignedRoster?.students.length ?? 0} assigned student(s)
              </p>
            </div>
          )}
        </div>

        {/* Supervisor: My Assigned Teams & Students */}
        {activeRole === "supervisor" && (
          <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
            <div className="flex flex-wrap items-center justify-between gap-[10px] border-b border-[#e5e7eb] px-[16px] py-[12px]">
              <div>
                <h2 className="text-[14px] font-semibold text-[#111827]">
                  My Assigned Teams &amp; Students
                </h2>
                <p className="text-[12px] text-[#4b5563]">
                  Strictly scoped to teams assigned to you in {workspaceName}.
                </p>
              </div>
              <div className="flex items-center gap-[6px]">
                <button
                  type="button"
                  onClick={() => setSupervisorTab("teams")}
                  className={`h-[30px] rounded-[6px] px-[10px] text-[12px] font-medium tabular-nums transition ${
                    supervisorTab === "teams"
                      ? "bg-[#111827] text-white"
                      : "border border-[#e5e7eb] bg-white text-[#4b5563] hover:text-[#111827]"
                  }`}
                >
                  Assigned Teams ({assignedRoster?.teams.length ?? 0})
                </button>
                <button
                  type="button"
                  onClick={() => setSupervisorTab("students")}
                  className={`h-[30px] rounded-[6px] px-[10px] text-[12px] font-medium tabular-nums transition ${
                    supervisorTab === "students"
                      ? "bg-[#111827] text-white"
                      : "border border-[#e5e7eb] bg-white text-[#4b5563] hover:text-[#111827]"
                  }`}
                >
                  Assigned Students ({assignedRoster?.students.length ?? 0})
                </button>
              </div>
            </div>

            {isLoadingAssigned ? (
              <p className="px-[16px] py-[20px] text-center text-[12px] text-[#4b5563]">
                Loading assigned teams...
              </p>
            ) : supervisorTab === "teams" ? (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-[12px]">
                  <thead>
                    <tr className="h-[38px] border-b border-[#e5e7eb] bg-[#fafafa] text-[11px] font-semibold text-[#4b5563]">
                      <th className="px-[16px]">Team</th>
                      <th className="px-[12px]">Cohort</th>
                      <th className="px-[12px]">Members</th>
                      <th className="px-[16px]">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(assignedRoster?.teams ?? []).length === 0 ? (
                      <tr>
                        <td
                          colSpan={4}
                          className="px-[16px] py-[20px] text-center text-[#4b5563]"
                        >
                          No teams are currently assigned to you.
                        </td>
                      </tr>
                    ) : (
                      (assignedRoster?.teams ?? []).map((t) => {
                        const badge =
                          TEAM_STATUS_BADGE[t.status] ??
                          TEAM_STATUS_BADGE.forming;
                        return (
                          <tr
                            key={t.id}
                            className="h-[46px] border-b border-[#e5e7eb] last:border-b-0"
                          >
                            <td className="px-[16px] font-semibold text-[#111827]">
                              {t.team_name}
                            </td>
                            <td className="px-[12px] text-[#4b5563]">
                              {t.cohort}
                            </td>
                            <td className="px-[12px] tabular-nums text-[#111827]">
                              {t.accepted_member_count} / {t.max_team_size}
                            </td>
                            <td className="px-[16px]">
                              <span
                                className={`rounded-[4px] px-[7px] py-[2px] text-[11px] font-semibold ${badge.cls}`}
                              >
                                {badge.label}
                              </span>
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-[12px]">
                  <thead>
                    <tr className="h-[38px] border-b border-[#e5e7eb] bg-[#fafafa] text-[11px] font-semibold text-[#4b5563]">
                      <th className="px-[16px]">Student</th>
                      <th className="px-[12px]">Team</th>
                      <th className="px-[12px]">Role</th>
                      <th className="px-[16px]">Registration ID</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(assignedRoster?.students ?? []).length === 0 ? (
                      <tr>
                        <td
                          colSpan={4}
                          className="px-[16px] py-[20px] text-center text-[#4b5563]"
                        >
                          No students belong to your assigned teams yet.
                        </td>
                      </tr>
                    ) : (
                      (assignedRoster?.students ?? []).map((stu) => (
                        <tr
                          key={stu.user_id}
                          className="h-[46px] border-b border-[#e5e7eb] last:border-b-0"
                        >
                          <td className="px-[16px]">
                            <p className="font-semibold text-[#111827]">
                              {stu.full_name}
                            </p>
                            <p className="text-[11px] text-[#4b5563]">
                              {stu.email}
                            </p>
                          </td>
                          <td className="px-[12px] text-[#111827]">
                            {stu.team_name}
                          </td>
                          <td className="px-[12px] capitalize text-[#4b5563]">
                            {stu.role_in_team}
                          </td>
                          <td className="px-[16px]">
                            {stu.registration_id ? (
                              <span className="rounded-[4px] border border-[#e5e7eb] bg-[#fafafa] px-[7px] py-[2px] font-mono text-[11px] text-[#111827] tabular-nums">
                                {stu.registration_id}
                              </span>
                            ) : (
                              <span className="rounded-[4px] bg-[#fffbeb] px-[7px] py-[2px] text-[11px] font-medium text-[#92400e]">
                                Pending Registration ID
                              </span>
                            )}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
