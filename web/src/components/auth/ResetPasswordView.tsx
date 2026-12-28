import React, { useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Mail,
} from "lucide-react";
import { confirmPasswordReset, requestPasswordReset } from "../../api/auth";
import { AuthShell } from "./AuthShell";

interface ResetPasswordViewProps {
  resetToken: string | null;
  onNavigate: (hash: string) => void;
}

export function ResetPasswordView({
  resetToken,
  onNavigate,
}: ResetPasswordViewProps) {
  const [email, setEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [requestSent, setRequestSent] = useState(false);
  const [resetCompleted, setResetCompleted] = useState(false);

  const handleRequestSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);

    if (!email.trim()) {
      setErrorMessage("Please enter your university email address.");
      return;
    }

    setIsSubmitting(true);
    try {
      await requestPasswordReset(email.trim());
      setRequestSent(true);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Unable to send reset link."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleConfirmSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);

    if (!resetToken) {
      setErrorMessage("Missing password reset token.");
      return;
    }
    if (newPassword.length < 12) {
      setErrorMessage("Password must be at least 12 characters long.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setErrorMessage("Passwords do not match.");
      return;
    }

    setIsSubmitting(true);
    try {
      await confirmPasswordReset(resetToken, newPassword);
      setResetCompleted(true);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Unable to reset password."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthShell>
      {resetToken ? (
        <form
          onSubmit={handleConfirmSubmit}
          className="flex flex-col gap-[16px]"
          noValidate
        >
          <div className="flex flex-col gap-[6px]">
            <h1 className="text-[26px] font-semibold leading-[32px] tracking-[-0.025em] text-[#111827]">
              Set a new password
            </h1>
            <p className="text-[13px] font-normal leading-[20px] text-[#4b5563]">
              Choose a new password of at least 12 characters for your account.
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

          {resetCompleted ? (
            <div
              role="status"
              className="flex flex-col gap-[8px] rounded-[6px] bg-[#ecfdf5] p-[12px] text-[#065f46]"
            >
              <div className="flex items-start gap-[8px]">
                <CheckCircle2
                  aria-hidden="true"
                  strokeWidth={1.5}
                  className="mt-[2px] h-[16px] w-[16px] shrink-0"
                />
                <span className="text-[13px] font-semibold leading-[20px]">
                  Password updated successfully
                </span>
              </div>
              <p className="text-[12px] leading-[18px]">
                All previous sessions have been revoked. You can now sign in
                with your new password.
              </p>
            </div>
          ) : (
            <>
              <div className="flex flex-col gap-[6px]">
                <label
                  htmlFor="reset-new-password"
                  className="text-[13px] font-medium leading-[16px] text-[#111827]"
                >
                  New password
                </label>
                <div className="relative flex items-center">
                  <input
                    id="reset-new-password"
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
              </div>

              <div className="flex flex-col gap-[6px]">
                <label
                  htmlFor="reset-confirm-password"
                  className="text-[13px] font-medium leading-[16px] text-[#111827]"
                >
                  Confirm password
                </label>
                <input
                  id="reset-confirm-password"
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

              <button
                type="submit"
                disabled={isSubmitting}
                className="inline-flex h-[40px] w-full items-center justify-center gap-[8px] rounded-[6px] bg-[#2563eb] px-[14px] py-[10px] text-[13px] font-semibold leading-[20px] text-white transition hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isSubmitting && (
                  <Loader2
                    strokeWidth={1.5}
                    className="h-[15px] w-[15px] animate-spin"
                  />
                )}
                <span>{isSubmitting ? "Updating..." : "Reset Password"}</span>
              </button>
            </>
          )}

          <div className="h-px w-full bg-[#e5e7eb]" />

          <button
            type="button"
            onClick={() => onNavigate("#/sign-in")}
            className="inline-flex items-center gap-[6px] self-start text-[12px] font-semibold leading-[20px] text-[#111827] hover:text-[#2563eb]"
          >
            <ArrowLeft strokeWidth={1.5} className="h-[14px] w-[14px]" />
            <span>Back to Sign In</span>
          </button>
        </form>
      ) : (
        <form
          onSubmit={handleRequestSubmit}
          className="flex flex-col gap-[16px]"
          noValidate
        >
          <div className="flex flex-col gap-[6px]">
            <h1 className="text-[26px] font-semibold leading-[32px] tracking-[-0.025em] text-[#111827]">
              Reset your password
            </h1>
            <p className="text-[13px] font-normal leading-[20px] text-[#4b5563]">
              Enter your university email. If it matches an account, we&apos;ll
              send a reset link.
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

          <div className="flex flex-col gap-[6px]">
            <label
              htmlFor="reset-email"
              className="text-[13px] font-medium leading-[16px] text-[#111827]"
            >
              Email
            </label>
            <input
              id="reset-email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="student@example.edu"
              className="h-[40px] w-full rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] text-[13px] leading-[20px] text-[#111827] placeholder:text-[#4b5563] focus:border-[#2563eb] focus:outline-none focus:ring-1 focus:ring-[#2563eb]"
            />
          </div>

          <button
            type="submit"
            disabled={isSubmitting}
            className="inline-flex h-[40px] w-full items-center justify-center gap-[8px] rounded-[6px] bg-[#2563eb] px-[14px] py-[10px] text-[13px] font-semibold leading-[20px] text-white transition hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-60"
          >
            {isSubmitting && (
              <Loader2
                strokeWidth={1.5}
                className="h-[15px] w-[15px] animate-spin"
              />
            )}
            <span>{isSubmitting ? "Sending..." : "Send Reset Link"}</span>
          </button>

          <div className="h-px w-full bg-[#e5e7eb]" />

          {requestSent && (
            <div
              role="status"
              className="flex flex-col gap-[8px] rounded-[6px] bg-[#ecfdf5] p-[12px] text-[#065f46]"
            >
              <div className="flex items-start gap-[8px]">
                <Mail
                  aria-hidden="true"
                  strokeWidth={1.5}
                  className="mt-[2px] h-[16px] w-[16px] shrink-0"
                />
                <span className="text-[13px] font-semibold leading-[20px]">
                  Reset link sent — check your inbox and spam folder
                </span>
              </div>
              <p className="text-[12px] leading-[18px]">
                If an account matches that email, the reset link will arrive
                shortly.
              </p>
            </div>
          )}

          <button
            type="button"
            onClick={() => onNavigate("#/sign-in")}
            className="inline-flex items-center gap-[6px] self-start text-[12px] font-semibold leading-[20px] text-[#111827] hover:text-[#2563eb]"
          >
            <ArrowLeft strokeWidth={1.5} className="h-[14px] w-[14px]" />
            <span>Back to Sign In</span>
          </button>
        </form>
      )}
    </AuthShell>
  );
}
