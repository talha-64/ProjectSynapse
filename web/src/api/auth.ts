import type { AuthTokenResponse, MeResponse } from "../types/auth";
import { ApiError, apiFetch, parseErrorMessage } from "./client";

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface FirstLoginPasswordPayload {
  current_password: string;
  new_password: string;
}

export async function registerAccount(
  payload: RegisterPayload
): Promise<AuthTokenResponse> {
  const response = await apiFetch("/api/v1/auth/register", {
    method: "POST",
    skipAuth: true,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as AuthTokenResponse;
}

export async function loginAccount(
  payload: LoginPayload
): Promise<AuthTokenResponse> {
  const response = await apiFetch("/api/v1/auth/login", {
    method: "POST",
    skipAuth: true,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as AuthTokenResponse;
}

export async function changeFirstLoginPassword(
  payload: FirstLoginPasswordPayload
): Promise<AuthTokenResponse> {
  const response = await apiFetch("/api/v1/auth/first-login-password", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as AuthTokenResponse;
}

export async function logoutAccount(refreshToken: string): Promise<void> {
  await apiFetch("/api/v1/auth/logout", {
    method: "POST",
    skipAuth: true,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: refreshToken }),
  }).catch(() => undefined);
}

export async function fetchMe(): Promise<MeResponse> {
  const response = await apiFetch("/api/v1/auth/me");
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as MeResponse;
}

export async function requestPasswordReset(
  email: string
): Promise<{ message: string }> {
  const response = await apiFetch("/api/v1/auth/password-reset/request", {
    method: "POST",
    skipAuth: true,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email }),
  });
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as { message: string };
}

export async function confirmPasswordReset(
  token: string,
  newPassword: string
): Promise<{ message: string }> {
  const response = await apiFetch("/api/v1/auth/password-reset/confirm", {
    method: "POST",
    skipAuth: true,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ token, new_password: newPassword }),
  });
  if (!response.ok) {
    throw new ApiError(await parseErrorMessage(response), response.status);
  }
  return (await response.json()) as { message: string };
}
