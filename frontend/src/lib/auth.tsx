// Phase 3 — authentication state for the whole app.
// AuthProvider loads the current user once (GET /auth/me/) and shares it
// with every page through React context, so pages never fetch the user
// themselves. Login/register call the Phase 2 auth endpoints and store
// the JWT pair via the API client (see lib/api.ts).
"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { api, clearTokens, getAccessToken, saveTokens } from "./api";
import type { MeResponse, User } from "./types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (data: {
    username: string;
    email: string;
    first_name: string;
    last_name: string;
    password: string;
  }) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    // No token yet (e.g. landing page) means "not logged in", not an error.
    if (!getAccessToken()) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const res = await api.get<MeResponse>("/auth/me/");
      setUser(res.data.user);
    } catch {
      // A bad/expired token that refresh could not fix: treat as logged out.
      // (The api interceptor already tried a refresh before giving up.)
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.post<{ access: string; refresh: string; user: User }>(
      "/auth/login/",
      { username, password },
    );
    saveTokens(res.data.access, res.data.refresh);
    setUser(res.data.user);
  }, []);

  const register = useCallback(
    async (data: {
      username: string;
      email: string;
      first_name: string;
      last_name: string;
      password: string;
    }) => {
      const res = await api.post<{ access: string; refresh: string; user: User }>(
        "/auth/register/",
        data,
      );
      saveTokens(res.data.access, res.data.refresh);
      setUser(res.data.user);
    },
    [],
  );

  const logout = useCallback(async () => {
    // Best effort: tell the backend to blacklist the refresh token,
    // but log out locally even if that call fails (e.g. server down).
    const refresh = window.localStorage.getItem("devsync_refresh");
    try {
      if (refresh) await api.post("/auth/logout/", { refresh });
    } catch {
      // Ignore — local logout still happens below.
    }
    clearTokens();
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, loading, login, register, logout, refreshUser }),
    [user, loading, login, register, logout, refreshUser],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>.");
  return ctx;
}
