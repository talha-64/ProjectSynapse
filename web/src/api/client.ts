import type { AuthTokenResponse } from "../types/auth";

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

interface TokenStore {
  getAccessToken: () => string | null;
  getRefreshToken: () => string | null;
  getActiveWorkspaceId: () => string | null;
  onTokensRefreshed: (response: AuthTokenResponse) => void;
  onAuthFailure: () => void;
}

let tokenStore: TokenStore | null = null;
let inflightRefresh: Promise<string | null> | null = null;

export function configureApiTokenStore(store: TokenStore | null): void {
  tokenStore = store;
  inflightRefresh = null;
}

export async function parseErrorMessage(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as {
      detail?:
        | string
        | { code?: string; message?: string }
        | Array<{ msg?: string }>;
    };
    if (typeof data?.detail === "string" && data.detail) {
      return data.detail;
    }
    if (
      data?.detail &&
      !Array.isArray(data.detail) &&
      typeof data.detail === "object" &&
      data.detail.message
    ) {
      return data.detail.message;
    }
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      return data.detail[0].msg;
    }
  } catch {
    // Ignore non-JSON error bodies.
  }
  return `Request failed with status ${response.status}`;
}

async function performSingleFlightRefresh(): Promise<string | null> {
  if (!tokenStore) return null;
  const refreshToken = tokenStore.getRefreshToken();
  if (!refreshToken) {
    tokenStore.onAuthFailure();
    return null;
  }

  if (!inflightRefresh) {
    inflightRefresh = (async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            refresh_token: refreshToken,
            workspace_id: tokenStore?.getActiveWorkspaceId() ?? null,
          }),
        });
        if (!res.ok) {
          tokenStore?.onAuthFailure();
          return null;
        }
        const data = (await res.json()) as AuthTokenResponse;
        tokenStore?.onTokensRefreshed(data);
        return data.access_token;
      } catch {
        tokenStore?.onAuthFailure();
        return null;
      } finally {
        inflightRefresh = null;
      }
    })();
  }

  return inflightRefresh;
}

export interface ApiFetchOptions extends RequestInit {
  skipAuth?: boolean;
  timeoutMs?: number;
}

const DEFAULT_TIMEOUT_MS = 15000;

async function fetchWithTimeout(
  url: string,
  init: RequestInit,
  timeoutMs: number
): Promise<Response> {
  if (init.signal || timeoutMs <= 0) {
    return fetch(url, init);
  }
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await fetch(url, { ...init, signal: controller.signal });
  } catch (err) {
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiError(
        `Request timed out. Verify the backend API is running at ${API_BASE_URL}.`,
        408
      );
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

export async function apiFetch(
  path: string,
  options: ApiFetchOptions = {}
): Promise<Response> {
  const {
    skipAuth = false,
    timeoutMs = DEFAULT_TIMEOUT_MS,
    headers: rawHeaders,
    ...rest
  } = options;
  const headers = new Headers(rawHeaders);

  if (!skipAuth && tokenStore) {
    const token = tokenStore.getAccessToken();
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  const url = path.startsWith("http") ? path : `${API_BASE_URL}${path}`;
  let response = await fetchWithTimeout(url, { ...rest, headers }, timeoutMs);

  if (response.status === 401 && !skipAuth && tokenStore) {
    const freshToken = await performSingleFlightRefresh();
    if (freshToken) {
      const retryHeaders = new Headers(rawHeaders);
      retryHeaders.set("Authorization", `Bearer ${freshToken}`);
      response = await fetchWithTimeout(
        url,
        { ...rest, headers: retryHeaders },
        timeoutMs
      );
    }
  }

  return response;
}
