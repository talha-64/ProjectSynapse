import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { apiFetch, configureApiTokenStore } from "../api/client";
import { AuthProvider } from "../context/AuthContext";

vi.mock("../api/auth", () => ({
  loginAccount: vi.fn(),
  registerAccount: vi.fn(),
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

describe("AuthFlows (Sign In, Sign Up, Reset Password & 401 refresh)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.localStorage.clear();
    window.location.hash = "#/sign-in";
  });

  it("renders Sign In without self-selected Role picker and authenticates via email + password", async () => {
    vi.mocked(loginAccount).mockResolvedValueOnce({
      access_token: "acc-1",
      refresh_token: "ref-1",
      token_type: "bearer",
      expires_in: 900,
      user: {
        id: "u-1",
        email: "talha@student.edu",
        full_name: "Muhammad Talha",
        registration_id: "FYPCS-F26-RG278",
        is_active: true,
        created_at: "2026-12-20T00:00:00Z",
      },
      workspaces: [],
      active_workspace: null,
      active_role: null,
    });

    render(
      <AuthProvider>
        <App />
      </AuthProvider>
    );

    expect(screen.getByRole("heading", { level: 1, name: "Sign in" })).toBeInTheDocument();
    expect(screen.queryByText("Role / Mode")).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Email"), {
      target: { value: "talha@student.edu" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "a-very-strong-passphrase-2026" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(loginAccount).toHaveBeenCalledWith({
        email: "talha@student.edu",
        password: "a-very-strong-passphrase-2026",
      });
    });
  });

  it("validates 12-char password on Sign Up and allows student/supervisor/evaluator roles only", async () => {
    window.location.hash = "#/sign-up";
    render(
      <AuthProvider>
        <App />
      </AuthProvider>
    );

    expect(screen.getByRole("radio", { name: "Student Submitter" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Supervisor" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "Faculty Evaluator" })).toBeInTheDocument();
    expect(screen.queryByRole("radio", { name: "Tenant Admin" })).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Full name"), {
      target: { value: "Muhammad Talha" },
    });
    fireEvent.change(screen.getByLabelText("Email"), {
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

    // Token-confirm state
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
              created_at: "2026-12-20T00:00:00Z",
            },
            workspaces: [],
            active_workspace: null,
            active_role: null,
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
