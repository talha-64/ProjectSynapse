import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { apiFetch, configureApiTokenStore } from "../api/client";
import { AuthProvider } from "../context/AuthContext";

vi.mock("../api/auth", () => ({
  loginAccount: vi.fn(),
  registerAccount: vi.fn(),
  changeFirstLoginPassword: vi.fn(),
  logoutAccount: vi.fn(),
  fetchMe: vi.fn(),
  requestPasswordReset: vi.fn(),
  confirmPasswordReset: vi.fn(),
}));

import {
  confirmPasswordReset,
  loginAccount,
  registerAccount,
  requestPasswordReset,
} from "../api/auth";

describe("AuthFlows (Sign In, Student-Only Sign Up, First-Login Gate, Reset & 401 refresh)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
    window.location.hash = "#/sign-in";
  });

  it("renders Sign In with automatic role helper copy and routes must_change_password users to First-Login gate", async () => {
    vi.mocked(loginAccount).mockResolvedValueOnce({
      access_token: "acc-1",
      refresh_token: "ref-1",
      token_type: "bearer",
      expires_in: 900,
      user: {
        id: "u-staff",
        email: "asima@example.edu",
        full_name: "Ma'am Asima Afzal",
        registration_id: null,
        is_active: true,
        must_change_password: true,
        created_at: "2026-12-28T00:00:00Z",
      },
      workspaces: [],
      active_workspace: null,
      active_role: null,
      is_convener: false,
    });

    render(
      <AuthProvider>
        <App />
      </AuthProvider>
    );

    expect(screen.getByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(
      screen.getByText(
        "Role and workspace scope are assigned automatically after sign-in."
      )
    ).toBeInTheDocument();
    expect(screen.queryByText("Role / Mode")).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "asima@example.edu" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "Syn-Temporary12345" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    expect(
      await screen.findByRole("heading", {
        level: 1,
        name: "First-Login Password Change",
      })
    ).toBeInTheDocument();
  });

  it("renders Student-Only Sign Up without role toggle or Registration ID field and validates 12-char password", async () => {
    window.location.hash = "#/sign-up";
    render(
      <AuthProvider>
        <App />
      </AuthProvider>
    );

    expect(
      screen.getByText("Register as a student submitter with your university email.")
    ).toBeInTheDocument();
    expect(
      screen.getByText(
        "Official Registration IDs are assigned by the FYP Convener or Tenant Admin."
      )
    ).toBeInTheDocument();
    expect(screen.queryByRole("radiogroup")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Registration ID")).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Full name"), {
      target: { value: "Muhammad Talha" },
    });
    fireEvent.change(screen.getByLabelText("University email"), {
      target: { value: "talha@student.edu" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "short" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Create Account" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "at least 12 characters"
    );
    expect(registerAccount).not.toHaveBeenCalled();
  });

  it("handles Reset Password request confirmation and token-confirm view", async () => {
    vi.mocked(requestPasswordReset).mockResolvedValueOnce({
      message: "If an account matches that email, the reset link will arrive shortly.",
    });
    window.location.hash = "#/reset-password";

    render(
      <AuthProvider>
        <App />
      </AuthProvider>
    );

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "talha@student.edu" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Send Reset Link" }));

    expect(
      await screen.findByText("Reset link sent — check your inbox and spam folder")
    ).toBeInTheDocument();

    vi.mocked(confirmPasswordReset).mockResolvedValueOnce({
      message: "Password updated.",
    });
    window.location.hash = "#/reset-password?token=valid-reset-token-123456";
    fireEvent(window, new HashChangeEvent("hashchange"));

    const newPwInput = await screen.findByLabelText("New password");
    fireEvent.change(newPwInput, {
      target: { value: "new-strong-passphrase-2026" },
    });
    fireEvent.change(screen.getByLabelText("Confirm password"), {
      target: { value: "new-strong-passphrase-2026" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Reset Password" }));

    expect(
      await screen.findByText("Password updated successfully")
    ).toBeInTheDocument();
  });

  it("retries with refreshed Bearer token once on 401 response", async () => {
    const fetchSpy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(new Response(null, { status: 401 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "fresh-access-token",
            refresh_token: "fresh-refresh-token",
            token_type: "bearer",
            expires_in: 900,
            user: {
              id: "u-1",
              email: "a@b.edu",
              full_name: "A",
              registration_id: null,
              is_active: true,
              must_change_password: false,
              created_at: "2026-12-28T00:00:00Z",
            },
            workspaces: [],
            active_workspace: null,
            active_role: null,
            is_convener: false,
          }),
          { status: 200, headers: { "Content-Type": "application/json" } }
        )
      )
      .mockResolvedValueOnce(new Response(JSON.stringify({ ok: true }), { status: 200 }));

    const onRefreshed = vi.fn();
    configureApiTokenStore({
      getAccessToken: () => "expired-token",
      getRefreshToken: () => "old-refresh-token",
      getActiveWorkspaceId: () => "ws-1",
      onTokensRefreshed: onRefreshed,
      onAuthFailure: vi.fn(),
    });

    const response = await apiFetch("/api/v1/proposals");
    expect(response.status).toBe(200);
    expect(onRefreshed).toHaveBeenCalledTimes(1);
    expect(fetchSpy).toHaveBeenCalledTimes(3);

    fetchSpy.mockRestore();
    configureApiTokenStore(null);
  });
});
