import React, { useState } from "react";
import { AlertCircle, Eye, EyeOff, Loader2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { AuthShell } from "./AuthShell";

interface FirstLoginPasswordViewProps {
  onComplete: (nextHash: string) => void;
}

export function FirstLoginPasswordView({
  onComplete,
}: FirstLoginPasswordViewProps) {
  const { completeFirstLoginPasswordChange, logout } = useAuth();
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);

    if (!currentPassword) {
      setErrorMessage("Please enter your current temporary password.");
      return;
    }
    if (newPassword.length < 12) {
      setErrorMessage("New password must be at least 12 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setErrorMessage("Passwords do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await completeFirstLoginPasswordChange({
        current_password: currentPassword,
        new_password: newPassword,
      });
      onComplete(res.active_workspace ? "#/home" : "#/workspaces");
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Unable to update password."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthShell>
      <form onSubmit={handleSubmit} className="flex flex-col gap-[16px]" noValidate>
        <div className="flex flex-col gap-[6px]">
          <h1 className="text-[24px] font-semibold leading-[30px] tracking-[-0.025em] text-[#111827]">
            First-Login Password Change
          </h1>
          <p className="text-[13px] font-normal leading-[20px] text-[#4b5563]">
            Set a new password before entering your workspace.
          </p>
        </div>

        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-[8px] rounded-[6px] border border-[#fecaca] bg-[#fef2f2] px-[12px] py-[10px] text-[12px] leading-[18px] text-[#991b1b]"
          >
            <AlertCircle
              aria-hidden="true"
              strokeWidth={1.5}
              className="mt-[1px] h-[15px] w-[15px] shrink-0"
            />
            <span>{errorMessage}</span>
          </div>
        )}

        <div className="flex flex-col gap-[12px]">
          <div className="flex flex-col gap-[6px]">
            <label
              htmlFor="first-login-current"
              className="text-[13px] font-medium leading-[16px] text-[#111827]"
            >
              Current temporary password
            </label>
            <input
              id="first-login-current"
              type={showPassword ? "text" : "password"}
              autoComplete="current-password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              placeholder="Enter your temporary password"
              className="h-[40px] w-full rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] text-[13px] leading-[20px] text-[#111827] placeholder:text-[#4b5563] focus:border-[#2563eb] focus:outline-none focus:ring-1 focus:ring-[#2563eb]"
            />
          </div>

          <div className="flex flex-col gap-[6px]">
            <label
              htmlFor="first-login-new"
              className="text-[13px] font-medium leading-[16px] text-[#111827]"
            >
              New password
            </label>
            <div className="relative flex items-center">
              <input
                id="first-login-new"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                required
                minLength={12}
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                placeholder="Enter a new password"
                className="h-[40px] w-full rounded-[6px] border border-[#e5e7eb] bg-white pl-[12px] pr-[38px] text-[13px] leading-[20px] text-[#111827] placeholder:text-[#4b5563] focus:border-[#2563eb] focus:outline-none focus:ring-1 focus:ring-[#2563eb]"
              />
              <button
                type="button"
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((prev) => !prev)}
                className="absolute right-[10px] inline-flex items-center justify-center text-[#4b5563] hover:text-[#111827]"
              >
                {showPassword ? (
                  <EyeOff strokeWidth={1.5} className="h-[15px] w-[15px]" />
                ) : (
                  <Eye strokeWidth={1.5} className="h-[15px] w-[15px]" />
                )}
              </button>
            </div>
            <p className="text-[11px] font-normal leading-[16px] text-[#4b5563]">
              Use at least 12 characters.
            </p>
          </div>

          <div className="flex flex-col gap-[6px]">
            <label
              htmlFor="first-login-confirm"
              className="text-[13px] font-medium leading-[16px] text-[#111827]"
            >
              Confirm password
            </label>
            <input
              id="first-login-confirm"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              required
              minLength={12}
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              placeholder="Re-enter your new password"
              className="h-[40px] w-full rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] text-[13px] leading-[20px] text-[#111827] placeholder:text-[#4b5563] focus:border-[#2563eb] focus:outline-none focus:ring-1 focus:ring-[#2563eb]"
            />
          </div>
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="inline-flex h-[40px] w-full items-center justify-center gap-[8px] rounded-[6px] bg-[#2563eb] px-[14px] py-[10px] text-[13px] font-semibold leading-[20px] text-white transition hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isSubmitting && (
            <Loader2 strokeWidth={1.5} className="h-[15px] w-[15px] animate-spin" />
          )}
          <span>{isSubmitting ? "Updating..." : "Set New Password"}</span>
        </button>

        <div className="h-px w-full bg-[#e5e7eb]" />

        <button
          type="button"
          onClick={() => void logout()}
          className="self-center text-[12px] font-medium text-[#4b5563] hover:text-[#111827]"
        >
          Sign out
        </button>
      </form>
    </AuthShell>
  );
}
