import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Copy,
  Info,
  Loader2,
  Plus,
  X,
} from "lucide-react";
import {
  listWorkspaceStaff,
  provisionStaffAccount,
  updateStaffConvener,
} from "../../api/governance";
import {
  formatRoleLabel,
  type ProvisionableStaffRole,
  type StaffAccount,
} from "../../types/auth";

export function StaffProvisioningView() {
  const [staff, setStaff] = useState<StaffAccount[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<ProvisionableStaffRole>("supervisor");
  const [isConvener, setIsConvener] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [oneTimeCredentials, setOneTimeCredentials] = useState<{
    email: string;
    temporaryPassword: string;
  } | null>(null);

  const loadStaff = async () => {
    setIsLoading(true);
    setErrorMessage(null);
    try {
      const res = await listWorkspaceStaff();
      setStaff(res.items);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to load staff accounts."
      );
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void loadStaff();
  }, []);

  const handleProvision = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);
    setIsSubmitting(true);
    try {
      const created = await provisionStaffAccount({
        full_name: fullName.trim(),
        email: email.trim(),
        role,
        is_convener: role === "faculty_evaluator" ? isConvener : false,
      });
      setStaff((prev) => [...prev, created.staff]);
      setOneTimeCredentials({
        email: created.staff.email,
        temporaryPassword: created.temporary_password,
      });
      setFullName("");
      setEmail("");
      setRole("supervisor");
      setIsConvener(false);
      setIsDrawerOpen(false);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to provision staff."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleToggleConvener = async (member: StaffAccount) => {
    setErrorMessage(null);
    try {
      const updated = await updateStaffConvener(
        member.user_id,
        !member.is_convener
      );
      setStaff((prev) =>
        prev.map((s) => (s.user_id === updated.user_id ? updated : s))
      );
    } catch (err) {
      setErrorMessage(
        err instanceof Error
          ? err.message
          : "Failed to update is_convener flag."
      );
    }
  };

  return (
    <section
      aria-label="Staff Provisioning"
      className="relative flex h-full min-h-0 w-full flex-col overflow-y-auto bg-white px-[20px] py-[20px] lg:px-[32px] lg:py-[24px]"
    >
      <div className="mx-auto flex w-full max-w-[1040px] flex-col gap-[20px]">
        <div className="flex flex-wrap items-start justify-between gap-[12px]">
          <div className="flex flex-col gap-[4px]">
            <p className="text-[12px] font-semibold text-[#0f766e]">
              Tenant administration
            </p>
            <h1 className="text-[24px] font-semibold leading-[32px] tracking-[-0.024em] text-[#111827]">
              Staff Provisioning
            </h1>
            <p className="text-[13px] text-[#4b5563]">
              Provision supervisor and faculty evaluator accounts for this
              tenant.
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setErrorMessage(null);
              setIsDrawerOpen(true);
            }}
            className="inline-flex h-[36px] items-center gap-[6px] rounded-[6px] bg-[#2563eb] px-[12px] text-[12px] font-semibold text-white transition hover:bg-[#1d4ed8]"
          >
            <Plus strokeWidth={1.5} className="h-[15px] w-[15px]" />
            <span>Provision Staff</span>
          </button>
        </div>

        <div className="flex items-start gap-[10px] rounded-[6px] border border-[#99f6e4] bg-[#f0fdfa] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#0f766e]">
          <Info strokeWidth={1.5} className="mt-[1px] h-[15px] w-[15px] shrink-0" />
          <span>
            Only Faculty Evaluators can be granted the{" "}
            <code className="font-mono font-semibold">is_convener</code>{" "}
            capability. It allows supervisor allocation and official
            registration ID edits.
          </span>
        </div>

        {oneTimeCredentials && (
          <div
            role="status"
            className="flex flex-wrap items-center justify-between gap-[12px] rounded-[6px] border border-[#a7f3d0] bg-[#ecfdf5] px-[14px] py-[12px] text-[12px] text-[#065f46]"
          >
            <div className="flex items-start gap-[8px]">
              <CheckCircle2 strokeWidth={1.5} className="mt-[1px] h-[16px] w-[16px] shrink-0" />
              <div>
                <p className="font-semibold">
                  Staff account provisioned for {oneTimeCredentials.email}
                </p>
                <p className="mt-0.5">
                  One-time temporary password (shown once):{" "}
                  <code className="rounded bg-white px-[6px] py-[2px] font-mono font-semibold text-[#111827]">
                    {oneTimeCredentials.temporaryPassword}
                  </code>
                </p>
              </div>
            </div>
            <div className="flex items-center gap-[8px]">
              <button
                type="button"
                onClick={() =>
                  void navigator.clipboard?.writeText(
                    oneTimeCredentials.temporaryPassword
                  )
                }
                className="inline-flex items-center gap-[4px] rounded-[6px] border border-[#a7f3d0] bg-white px-[8px] py-[4px] text-[11px] font-semibold text-[#065f46]"
              >
                <Copy strokeWidth={1.5} className="h-[13px] w-[13px]" />
                <span>Copy</span>
              </button>
              <button
                type="button"
                onClick={() => setOneTimeCredentials(null)}
                className="text-[11px] font-medium underline"
              >
                Dismiss
              </button>
            </div>
          </div>
        )}

        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-[8px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[12px] py-[10px] text-[12px] text-[#991b1b]"
          >
            <AlertCircle strokeWidth={1.5} className="mt-[1px] h-[15px] w-[15px] shrink-0" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* Staff Accounts Table (Figma 109:1537) */}
        <div className="overflow-hidden rounded-[8px] border border-[#e5e7eb] bg-white">
          <div className="border-b border-[#e5e7eb] px-[16px] py-[12px]">
            <h2 className="text-[14px] font-semibold text-[#111827]">
              Staff accounts
            </h2>
          </div>
          {isLoading ? (
            <div className="flex items-center justify-center gap-[8px] py-[32px] text-[12px] text-[#4b5563]">
              <Loader2 strokeWidth={1.5} className="h-[15px] w-[15px] animate-spin" />
              <span>Loading staff accounts...</span>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full border-collapse text-left text-[12px]">
                <thead>
                  <tr className="h-[38px] border-b border-[#e5e7eb] bg-[#fafafa] text-[11px] font-semibold text-[#4b5563]">
                    <th className="px-[16px]">Staff member</th>
                    <th className="px-[12px]">Role</th>
                    <th className="px-[12px]">is_convener</th>
                    <th className="px-[12px]">Invite &amp; credentials</th>
                    <th className="px-[16px]">First sign-in</th>
                  </tr>
                </thead>
                <tbody>
                  {staff.length === 0 ? (
                    <tr>
                      <td
                        colSpan={5}
                        className="px-[16px] py-[24px] text-center text-[#4b5563]"
                      >
                        No staff accounts provisioned yet.
                      </td>
                    </tr>
                  ) : (
                    staff.map((member) => (
                      <tr
                        key={member.user_id}
                        className="h-[56px] border-b border-[#e5e7eb] last:border-b-0"
                      >
                        <td className="px-[16px]">
                          <div className="font-semibold text-[#111827]">
                            {member.full_name}
                          </div>
                          <div className="text-[11px] text-[#4b5563]">
                            {member.email}
                          </div>
                        </td>
                        <td className="px-[12px]">
                          <div className="font-medium text-[#111827]">
                            {formatRoleLabel(member.role)}
                          </div>
                          <div className="font-mono text-[11px] text-[#4b5563]">
                            {member.role}
                          </div>
                        </td>
                        <td className="px-[12px]">
                          {member.role === "faculty_evaluator" ? (
                            <button
                              type="button"
                              aria-label={`Toggle convener for ${member.full_name}`}
                              onClick={() => void handleToggleConvener(member)}
                              className={`rounded-[4px] border px-[8px] py-[2px] text-[11px] font-semibold transition ${
                                member.is_convener
                                  ? "border-[#99f6e4] bg-[#f0fdfa] text-[#0f766e]"
                                  : "border-[#e5e7eb] bg-white text-[#4b5563] hover:bg-[#fafafa]"
                              }`}
                            >
                              {member.is_convener ? "On" : "Off"}
                            </button>
                          ) : (
                            <span className="text-[11px] text-[#4b5563]">
                              Not eligible
                            </span>
                          )}
                        </td>
                        <td className="px-[12px]">
                          <div className="font-medium text-[#111827]">
                            {member.invite_status === "invited"
                              ? "Invite sent"
                              : "Accepted"}
                          </div>
                          <div className="text-[11px] text-[#4b5563]">
                            {member.credentials_status === "temporary_issued"
                              ? "Temporary credentials issued"
                              : "Temporary credentials replaced"}
                          </div>
                        </td>
                        <td className="px-[16px]">
                          {member.must_change_password ? (
                            <span className="rounded-[4px] bg-[#fffbeb] px-[7px] py-[2px] text-[11px] font-semibold text-[#92400e]">
                              Forced password change pending
                            </span>
                          ) : (
                            <span className="rounded-[4px] bg-[#ecfdf5] px-[7px] py-[2px] text-[11px] font-semibold text-[#065f46]">
                              Password changed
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
      </div>

      {/* Provision Staff Drawer (Figma 109:1759) */}
      {isDrawerOpen && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-[#111827]/40"
          role="dialog"
          aria-modal="true"
          aria-label="Provision Staff"
        >
          <div className="flex h-full w-full max-w-[440px] flex-col justify-between border-l border-[#e5e7eb] bg-white p-[24px] shadow-xl">
            <form
              id="provision-staff-form"
              onSubmit={handleProvision}
              className="flex flex-col gap-[16px] overflow-y-auto"
            >
              <div className="flex items-start justify-between">
                <div>
                  <h2 className="text-[18px] font-semibold text-[#111827]">
                    Provision Staff
                  </h2>
                  <p className="text-[12px] text-[#4b5563]">
                    Create a staff account and send a first-login invite.
                  </p>
                </div>
                <button
                  type="button"
                  aria-label="Close drawer"
                  onClick={() => setIsDrawerOpen(false)}
                  className="inline-flex h-[28px] w-[28px] items-center justify-center rounded-[6px] text-[#4b5563] hover:bg-[#f3f4f6]"
                >
                  <X strokeWidth={1.5} className="h-[16px] w-[16px]" />
                </button>
              </div>

              <div className="flex flex-col gap-[6px]">
                <label
                  htmlFor="staff-fullname"
                  className="text-[12px] font-medium text-[#111827]"
                >
                  Full name
                </label>
                <input
                  id="staff-fullname"
                  type="text"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Dr. Amina Raza"
                  className="h-[38px] rounded-[6px] border border-[#e5e7eb] px-[10px] text-[13px] text-[#111827] focus:border-[#2563eb] focus:outline-none"
                />
              </div>

              <div className="flex flex-col gap-[6px]">
                <label
                  htmlFor="staff-email"
                  className="text-[12px] font-medium text-[#111827]"
                >
                  University email
                </label>
                <input
                  id="staff-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="amina.raza@example.edu"
                  className="h-[38px] rounded-[6px] border border-[#e5e7eb] px-[10px] text-[13px] text-[#111827] focus:border-[#2563eb] focus:outline-none"
                />
              </div>

              <div className="flex flex-col gap-[6px]">
                <label
                  htmlFor="staff-role"
                  className="text-[12px] font-medium text-[#111827]"
                >
                  Role
                </label>
                <select
                  id="staff-role"
                  value={role}
                  onChange={(e) => {
                    const next = e.target.value as ProvisionableStaffRole;
                    setRole(next);
                    if (next !== "faculty_evaluator") {
                      setIsConvener(false);
                    }
                  }}
                  className="h-[38px] rounded-[6px] border border-[#e5e7eb] bg-white px-[10px] text-[13px] text-[#111827] focus:border-[#2563eb] focus:outline-none"
                >
                  <option value="supervisor">Supervisor</option>
                  <option value="faculty_evaluator">Faculty Evaluator</option>
                </select>
                <p className="text-[11px] text-[#4b5563]">
                  Available roles: Supervisor or Faculty Evaluator.
                </p>
              </div>

              <label className="flex items-start gap-[10px] rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[12px]">
                <input
                  type="checkbox"
                  checked={isConvener}
                  disabled={role !== "faculty_evaluator"}
                  onChange={(e) => setIsConvener(e.target.checked)}
                  className="mt-[2px]"
                />
                <div className="flex flex-col gap-[2px]">
                  <span className="text-[12px] font-semibold text-[#111827]">
                    Initial is_convener flag
                  </span>
                  <span className="text-[11px] text-[#4b5563]">
                    Faculty Evaluators only. Grants supervisor allocation and
                    official registration ID edits.
                  </span>
                </div>
              </label>

              <div className="rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[12px] text-[11px] text-[#4b5563]">
                <p className="font-semibold text-[#111827]">First-login setup</p>
                <p className="mt-1">
                  Temporary credentials are generated on provisioning. Staff must
                  change their temporary password before entering the workspace.
                </p>
              </div>
            </form>

            <div className="flex items-center justify-end gap-[8px] border-t border-[#e5e7eb] pt-[14px]">
              <button
                type="button"
                onClick={() => setIsDrawerOpen(false)}
                className="h-[36px] rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] text-[12px] font-semibold text-[#111827]"
              >
                Cancel
              </button>
              <button
                type="submit"
                form="provision-staff-form"
                disabled={isSubmitting}
                className="inline-flex h-[36px] items-center gap-[6px] rounded-[6px] bg-[#2563eb] px-[14px] text-[12px] font-semibold text-white hover:bg-[#1d4ed8] disabled:opacity-60"
              >
                {isSubmitting && (
                  <Loader2 strokeWidth={1.5} className="h-[14px] w-[14px] animate-spin" />
                )}
                <span>Provision &amp; Send Invite</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
