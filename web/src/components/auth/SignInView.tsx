import React, { useState } from "react";
import { AlertCircle, Eye, EyeOff, Loader2 } from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { AuthShell } from "./AuthShell";

interface SignInViewProps {
  onNavigate: (hash: string) => void;
}

export function SignInView({ onNavigate }: SignInViewProps) {
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    setErrorMessage(null);

    const trimmedEmail = email.trim();
    if (!trimmedEmail || !password) {
      setErrorMessage("Please enter both your university email and password.");
      return;
    }

    setIsSubmitting(true);
    try {
      const res = await login({ email: trimmedEmail, password });
      if (res.user.must_change_password) {
        onNavigate("#/first-login-password");
      } else if (res.active_workspace) {
        onNavigate("#/home");
      } else {
        onNavigate("#/workspaces");
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Unable to sign in."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <AuthShell showFooter>
      <form onSubmit={handleSubmit} className="flex flex-col gap-[20px]" noValidate>
        <div className="flex flex-col gap-[6px]">
          <h1 className="text-[26px] font-semibold leading-[32px] tracking-[-0.025em] text-[#111827]">
            Sign in
          </h1>
          <p className="text-[13px] font-normal leading-[20px] text-[#4b5563]">
            Use your university account to continue.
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

        <div className="flex flex-col gap-[16px]">
          <div className="flex flex-col gap-[6px]">
            <label
              htmlFor="signin-email"
              className="text-[13px] font-medium leading-[16px] text-[#111827]"
            >
              Email
            </label>
            <input
              id="signin-email"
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
            <div className="flex items-center justify-between">
              <label
                htmlFor="signin-password"
                className="text-[13px] font-medium leading-[16px] text-[#111827]"
              >
                Password
              </label>
              <button
                type="button"
                onClick={() => onNavigate("#/reset-password")}
                className="text-[12px] font-medium leading-[16px] text-[#111827] hover:text-[#2563eb]"
              >
                Forgot password?
              </button>
            </div>
            <div className="relative flex items-center">
              <input
                id="signin-password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter your password"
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

          <p className="text-[11px] font-normal leading-[16px] text-[#4b5563]">
            Role and workspace scope are assigned automatically after sign-in.
          </p>
        </div>

        <button
          type="submit"
          disabled={isSubmitting}
          className="inline-flex h-[40px] w-full items-center justify-center gap-[8px] rounded-[6px] bg-[#2563eb] px-[14px] py-[10px] text-[13px] font-semibold leading-[20px] text-white transition hover:bg-[#1d4ed8] disabled:cursor-not-allowed disabled:opacity-60"
        >
          {isSubmitting && (
            <Loader2 strokeWidth={1.5} className="h-[15px] w-[15px] animate-spin" />
          )}
          <span>{isSubmitting ? "Signing in..." : "Sign In"}</span>
        </button>

        <div className="h-px w-full bg-[#e5e7eb]" />

        <div className="flex items-center justify-center gap-[5px] text-[13px] leading-[20px]">
          <span className="text-[#4b5563]">New to Synapse?</span>
          <button
            type="button"
            onClick={() => onNavigate("#/sign-up")}
            className="font-semibold text-[#111827] hover:text-[#2563eb]"
          >
            Sign Up
          </button>
        </div>
      </form>
    </AuthShell>
  );
}
