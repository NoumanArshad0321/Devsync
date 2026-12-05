// Phase 3 — the API client.
// One Axios instance for the whole app, so auth handling lives in exactly
// one place. Every request goes to the Django backend (Phase 2) at
// NEXT_PUBLIC_API_URL (default http://localhost:8000/api/v1).
//
// How auth works here (and why):
// - After login, the access + refresh JWTs are stored in localStorage.
//   (A known trade-off: httpOnly cookies would be safer against XSS, but
//   the Phase 2 backend issues Simple JWT bearer tokens, so the frontend
//   stores them and sends them as `Authorization: Bearer <token>`.)
// - A request interceptor attaches the access token automatically.
// - A response interceptor retries a failed request ONCE after refreshing
//   the access token (401 -> POST /auth/refresh/ -> retry). This is why
//   users are not logged out every 60 minutes when the token expires.
// - If the refresh also fails, both tokens are cleared and the user is
//   sent back to /login. Nothing sensitive is ever logged.
import axios, { type AxiosError, type InternalAxiosRequestConfig } from "axios";
import type { ApiErrorBody } from "./types";

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

const ACCESS_KEY = "devsync_access";
const REFRESH_KEY = "devsync_refresh";

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(REFRESH_KEY);
}

export function saveTokens(access: string, refresh: string): void {
  window.localStorage.setItem(ACCESS_KEY, access);
  window.localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens(): void {
  window.localStorage.removeItem(ACCESS_KEY);
  window.localStorage.removeItem(REFRESH_KEY);
}

// Pull a human-readable message out of the backend's error shape
// ({"error": {"message": ...}}) or fall back to a generic one.
export function apiErrorMessage(err: unknown, fallback = "Something went wrong."): string {
  const axiosErr = err as AxiosError<ApiErrorBody>;
  const message = axiosErr?.response?.data?.error?.message;
  if (typeof message === "string" && message.length > 0) return message;
  if (axiosErr?.response?.status === 403) return "You do not have permission to do that.";
  if (axiosErr?.response?.status === 404) return "That item was not found.";
  if (!axiosErr?.response) return "Could not reach the server. Is the backend running?";
  return fallback;
}

export const api = axios.create({ baseURL: API_URL });

// Attach the JWT to every request, so pages never handle tokens themselves.
api.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = getAccessToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Refresh-on-401: only one refresh attempt per failed request
// (the `_retry` flag stops an infinite refresh loop).
let refreshing: Promise<string | null> | null = null;

function refreshAccessToken(): Promise<string | null> {
  if (!refreshing) {
    const refresh = getRefreshToken();
    if (!refresh) return Promise.resolve(null);
    refreshing = api
      .post<{ access: string; refresh?: string }>("/auth/refresh/", { refresh })
      .then((res) => {
        // Simple JWT rotates the refresh token: store the new pair.
        saveTokens(res.data.access, res.data.refresh ?? refresh);
        return res.data.access;
      })
      .catch(() => {
        clearTokens();
        return null;
      })
      .finally(() => {
        refreshing = null;
      });
  }
  return refreshing;
}

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const original = error.config as (InternalAxiosRequestConfig & { _retry?: boolean }) | undefined;
    // Only refresh for real API calls that failed with 401, and only once.
    // The refresh endpoint itself must never trigger another refresh.
    if (
      error.response?.status === 401 &&
      original &&
      !original._retry &&
      !original.url?.includes("/auth/refresh/") &&
      !original.url?.includes("/auth/login/")
    ) {
      original._retry = true;
      const access = await refreshAccessToken();
      if (access) {
        original.headers.Authorization = `Bearer ${access}`;
        return api(original);
      }
      if (typeof window !== "undefined" && window.location.pathname !== "/login") {
        window.location.href = "/login";
      }
    }
    return Promise.reject(error);
  },
);
