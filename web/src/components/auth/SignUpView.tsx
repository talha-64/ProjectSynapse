import React, { useState } from "react";
import { AlertCircle, Eye, EyeOff, Loader2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import type { SelfRegisterRole } from "../../types/auth";
import { AuthShell } from "./AuthShell";

interface SignUpViewProps {
  onNavigate: (hash: string) => void;
}

const ROLE_OPTIONS: Array<{ value: SelfRegisterRole; label: string }> = [
  { value: "student_submitter", label: "Student Submitter" },
  { value: "supervisor", label: "Supervisor" },
  { value: "faculty_evaluator", label: "Faculty Evaluator" },
];

export function SignUpView({ onNavigate }: SignUpViewProps) {
  const { register } = useAuth();
  const [fullName, setFullName] = useState("");
  const [registrationId, setRegistrationId] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<SelfRegisterRole>("student_submitter");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);

    if (fullName.trim().length < 2) {
      setErrorMessage("Please enter your full name.");
      return;
    }
    if (!email.trim()) {
      setErrorMessage("Please enter your university email address.");
      return;
    }
    if (password.length < 12) {
      setErrorMessage("Password must be at least 12 characters long.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await register({
        full_name: fullName.trim(),
        registration_id: registrationId.trim() || null,
        email: email.trim(),
        password,
        role,
      });
      if (res.active_workspace) {
        onNavigate("#/proposals");
      } else {
        onNavigate("#/workspaces");
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Unable to create account."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthShell>
      <form onSubmit={handleSubmit} className="flex flex-col gap-[16px]" noValidate>
        <div className="flex flex-col gap-[6px]">
          <h1 className="text-[26px] font-semibold leading-[32px] tracking-[-0.025em] text-[#111827]">
            Create an account
          </h1>
          <p className="text-[13px] font-normal leading-[20px] text-[#4b5563]">
            Register with your university email address.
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
              htmlFor="signup-fullname"
              className="text-[13px] font-medium leading-[16px] text-[#111827]"
            >
              Full name
            </label>
            <input
              id="signup-fullname"
              type="text"
              autoComplete="name"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Muhammad Talha"
              className="h-[40px] w-full rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] text-[13px] leading-[20px] text-[#111827] placeholder:text-[#4b5563] focus:border-[#2563eb] focus:outline-none focus:ring-1 focus:ring-[#2563eb]"
            />
          </div>

          <div className="flex flex-col gap-[6px]">
            <label
              htmlFor="signup-regid"
              className="text-[13px] font-medium leading-[16px] text-[#111827]"
            >
              Registration ID
            </label>
            <input
              id="signup-regid"
              type="text"
              value={registrationId}
              onChange={(e) => setRegistrationId(e.target.value)}
              placeholder="FYPCS-F26-RG278"
              className="h-[40px] w-full rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] text-[13px] leading-[20px] text-[#111827] placeholder:text-[#4b5563] focus:border-[#2563eb] focus:outline-none focus:ring-1 focus:ring-[#2563eb]"
            />
          </div>

          <div className="flex flex-col gap-[6px]">
            <label
              htmlFor="signup-email"
              className="text-[13px] font-medium leading-[16px] text-[#111827]"
            >
              Email
            </label>
            <input
              id="signup-email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="student@example.edu"
              className="h-[40px] w-full rounded-[6px] border border-[#e5e7eb] bg-white px-[12px] text-[13px] leading-[20px] text-[#111827] placeholder:text-[#4b5563] focus:border-[#2563eb] focus:outline-none focus:ring-1 focus:ring-[#2563eb]"
            />
          </div>

          <div className="flex flex-col gap-[6px]">
            <span className="text-[13px] font-medium leading-[16px] text-[#111827]">
              Role
            </span>
            <div
              role="radiogroup"
              aria-label="Account role"
              className="grid grid-cols-3 gap-[4px] rounded-[6px] border border-[#e5e7eb] bg-[#fafafa] p-[4px]"
            >
              {ROLE_OPTIONS.map((option) => {
                const selected = role === option.value;
                return (
                  <button
                    key={option.value}
                    type="button"
                    role="radio"
                    aria-checked={selected}
                    onClick={() => setRole(option.value)}
                    className={`flex h-[32px] items-center justify-center rounded-[4px] px-[6px] text-center text-[11px] leading-[14px] transition ${
                      selected
                        ? "border border-[#e5e7eb] bg-white font-semibold text-[#111827]"
                        : "font-medium text-[#4b5563] hover:text-[#111827]"
                    }`}
                  >
                    {option.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex flex-col gap-[6px]">
            <label
              htmlFor="signup-password"
              className="text-[13px] font-medium leading-[16px] text-[#111827]"
            >
              Password
            </label>
            <div className="relative flex items-center">
              <input
                id="signup-password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                required
                minLength={12}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Create a password"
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
              Use at least 12 characters. A unique passphrase works well.
            </p>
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
          <span>{isSubmitting ? "Creating Account..." : "Create Account"}</span>
        </button>

        <div className="h-px w-full bg-[#e5e7eb]" />

        <div className="flex items-center justify-center gap-[5px] text-[12px] leading-[16px]">
          <span className="text-[#4b5563]">Already have an account?</span>
          <button
            type="button"
            onClick={() => onNavigate("#/sign-in")}
            className="font-semibold text-[#111827] hover:text-[#2563eb]"
          >
            Sign in
          </button>
        </div>
      </form>
    </AuthShell>
  );
}
