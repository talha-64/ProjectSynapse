import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import {
  changeFirstLoginPassword,
  fetchMe,
  loginAccount,
  logoutAccount,
  registerAccount,
  type FirstLoginPasswordPayload,
  type LoginPayload,
  type RegisterPayload,
} from "../api/auth";
import { configureApiTokenStore } from "../api/client";
import { listWorkspaces, switchWorkspace } from "../api/workspaces";
import type {
  AuthTokenResponse,
  UserProfile,
  WorkspaceRole,
  WorkspaceSummary,
} from "../types/auth";

const STORAGE_KEY = "synapse.auth.session.v1";

interface PersistedTokens {
  accessToken: string;
  refreshToken: string;
  activeWorkspaceId: string | null;
}

function readStoredTokens(): PersistedTokens | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<PersistedTokens>;
    if (typeof parsed.accessToken === "string" && typeof parsed.refreshToken === "string") {
      return {
        accessToken: parsed.accessToken,
        refreshToken: parsed.refreshToken,
        activeWorkspaceId:
          typeof parsed.activeWorkspaceId === "string"
            ? parsed.activeWorkspaceId
            : null,
      };
    }
  } catch {
    // Ignore storage errors.
  }
  return null;
}

function writeStoredTokens(tokens: PersistedTokens | null): void {
  if (typeof window === "undefined") return;
  try {
    if (!tokens) {
      window.localStorage.removeItem(STORAGE_KEY);
    } else {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
    }
  } catch {
    // Ignore storage quota errors.
  }
}

export interface AuthContextValue {
  user: UserProfile | null;
  workspaces: WorkspaceSummary[];
  activeWorkspace: WorkspaceSummary | null;
  activeRole: WorkspaceRole | null;
  isConvener: boolean;
  isAuthenticated: boolean;
  isBootstrapping: boolean;
  login: (payload: LoginPayload) => Promise<AuthTokenResponse>;
  register: (payload: RegisterPayload) => Promise<AuthTokenResponse>;
  completeFirstLoginPasswordChange: (
    payload: FirstLoginPasswordPayload
  ) => Promise<AuthTokenResponse>;
  logout: () => Promise<void>;
  selectWorkspace: (workspaceId: string) => Promise<void>;
  refreshWorkspaces: () => Promise<void>;
  updateActiveWorkspaceSettings: (patch: {
    max_upload_size_mb: number;
    min_similarity_score_pct: number;
  }) => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export interface AuthProviderProps {
  children: React.ReactNode;
  initialSession?: {
    user: UserProfile;
    workspaces: WorkspaceSummary[];
    activeWorkspace: WorkspaceSummary | null;
    activeRole: WorkspaceRole | null;
    accessToken?: string;
    refreshToken?: string;
  };
}

export function AuthProvider({ children, initialSession }: AuthProviderProps) {
  const [user, setUser] = useState<UserProfile | null>(
    initialSession?.user ?? null
  );
  const [workspaces, setWorkspaces] = useState<WorkspaceSummary[]>(
    initialSession?.workspaces ?? []
  );
  const [activeWorkspace, setActiveWorkspace] =
    useState<WorkspaceSummary | null>(initialSession?.activeWorkspace ?? null);
  const [activeRole, setActiveRole] = useState<WorkspaceRole | null>(
    initialSession?.activeRole ?? null
  );
  const [isBootstrapping, setIsBootstrapping] = useState<boolean>(
    !initialSession && Boolean(readStoredTokens())
  );

  const tokensRef = useRef<PersistedTokens | null>(
    initialSession
      ? {
          accessToken: initialSession.accessToken ?? "test-access-token",
          refreshToken: initialSession.refreshToken ?? "test-refresh-token",
          activeWorkspaceId: initialSession.activeWorkspace?.id ?? null,
        }
      : readStoredTokens()
  );

  const clearSession = useCallback(() => {
    tokensRef.current = null;
    writeStoredTokens(null);
    setUser(null);
    setWorkspaces([]);
    setActiveWorkspace(null);
    setActiveRole(null);
  }, []);

  const applyTokenResponse = useCallback((res: AuthTokenResponse) => {
    const nextTokens: PersistedTokens = {
      accessToken: res.access_token,
      refreshToken: res.refresh_token,
      activeWorkspaceId: res.active_workspace?.id ?? null,
    };
    tokensRef.current = nextTokens;
    writeStoredTokens(nextTokens);
    setUser(res.user);
    setWorkspaces(res.workspaces);
    setActiveWorkspace(res.active_workspace);
    setActiveRole(res.active_role);
  }, []);

  useEffect(() => {
    configureApiTokenStore({
      getAccessToken: () => tokensRef.current?.accessToken ?? null,
      getRefreshToken: () => tokensRef.current?.refreshToken ?? null,
      getActiveWorkspaceId: () => tokensRef.current?.activeWorkspaceId ?? null,
      onTokensRefreshed: applyTokenResponse,
      onAuthFailure: clearSession,
    });
    return () => configureApiTokenStore(null);
  }, [applyTokenResponse, clearSession]);

  useEffect(() => {
    if (initialSession) return;
    const stored = tokensRef.current;
    if (!stored) {
      setIsBootstrapping(false);
      return;
    }

    let cancelled = false;
    setIsBootstrapping(true);
    fetchMe()
      .then((me) => {
        if (cancelled) return;
        setUser(me.user);
        setWorkspaces(me.workspaces);
        setActiveWorkspace(me.active_workspace);
        setActiveRole(me.active_role);
      })
      .catch(() => {
        if (!cancelled) clearSession();
      })
      .finally(() => {
        if (!cancelled) setIsBootstrapping(false);
      });

    return () => {
      cancelled = true;
    };
  }, [initialSession, clearSession]);

  const login = useCallback(
    async (payload: LoginPayload): Promise<AuthTokenResponse> => {
      const res = await loginAccount(payload);
      applyTokenResponse(res);
      return res;
    },
    [applyTokenResponse]
  );

  const register = useCallback(
    async (payload: RegisterPayload): Promise<AuthTokenResponse> => {
      const res = await registerAccount(payload);
      applyTokenResponse(res);
      return res;
    },
    [applyTokenResponse]
  );

  const completeFirstLoginPasswordChange = useCallback(
    async (payload: FirstLoginPasswordPayload): Promise<AuthTokenResponse> => {
      const res = await changeFirstLoginPassword(payload);
      applyTokenResponse(res);
      return res;
    },
    [applyTokenResponse]
  );

  const logout = useCallback(async () => {
    const refresh = tokensRef.current?.refreshToken;
    clearSession();
    if (refresh) {
      await logoutAccount(refresh);
    }
  }, [clearSession]);

  const selectWorkspace = useCallback(async (workspaceId: string) => {
    const switched = await switchWorkspace(workspaceId);
    const currentRefresh = tokensRef.current?.refreshToken ?? "";
    const nextTokens: PersistedTokens = {
      accessToken: switched.access_token,
      refreshToken: currentRefresh,
      activeWorkspaceId: switched.active_workspace.id,
    };
    tokensRef.current = nextTokens;
    writeStoredTokens(nextTokens);
    setActiveWorkspace(switched.active_workspace);
    setActiveRole(switched.active_role);
    setWorkspaces((prev) =>
      prev.map((ws) =>
        ws.id === switched.active_workspace.id ? switched.active_workspace : ws
      )
    );
  }, []);

  const refreshWorkspaces = useCallback(async () => {
    const data = await listWorkspaces();
    setWorkspaces(data.items);
    setActiveWorkspace((prev) => {
      if (!prev) return null;
      return data.items.find((ws) => ws.id === prev.id) ?? prev;
    });
  }, []);

  const updateActiveWorkspaceSettings = useCallback(
    (patch: {
      max_upload_size_mb: number;
      min_similarity_score_pct: number;
    }) => {
      setActiveWorkspace((prev) => (prev ? { ...prev, ...patch } : prev));
      setWorkspaces((prev) =>
        prev.map((ws) =>
          ws.id === activeWorkspace?.id ? { ...ws, ...patch } : ws
        )
      );
    },
    [activeWorkspace?.id]
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      workspaces,
      activeWorkspace,
      activeRole,
      isConvener: Boolean(
        activeRole === "faculty_evaluator" && activeWorkspace?.is_convener
      ),
      isAuthenticated: Boolean(user),
      isBootstrapping,
      login,
      register,
      completeFirstLoginPasswordChange,
      logout,
      selectWorkspace,
      refreshWorkspaces,
      updateActiveWorkspaceSettings,
    }),
    [
      user,
      workspaces,
      activeWorkspace,
      activeRole,
      isBootstrapping,
      login,
      register,
      completeFirstLoginPasswordChange,
      logout,
      selectWorkspace,
      refreshWorkspaces,
      updateActiveWorkspaceSettings,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}
