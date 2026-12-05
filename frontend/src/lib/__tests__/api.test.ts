// Phase 3 — tests for the API client (lib/api.ts).
// Covers the two behaviours pages rely on most:
// 1. A 401 triggers ONE token refresh, then the original request retries
//    and succeeds (this is why users are not logged out every 60 minutes).
// 2. A failed refresh clears the tokens, so a stale session never lingers.
// Also covers apiErrorMessage, which turns the backend's error shape into
// the text shown on the page.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import MockAdapter from "axios-mock-adapter";
import { api, apiErrorMessage, clearTokens, saveTokens } from "@/lib/api";

describe("api client — JWT refresh", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
    // jsdom gives us a real localStorage; start each test with a pair.
    saveTokens("old-access", "old-refresh");
    vi.stubGlobal("location", { href: "", pathname: "/dashboard" });
  });

  afterEach(() => {
    mock.restore();
    clearTokens();
    vi.unstubAllGlobals();
  });

  it("refreshes the access token once and retries the failed request", async () => {
    mock.onGet("/projects/").replyOnce(401);
    mock.onPost("/auth/refresh/").reply(200, {
      access: "new-access",
      refresh: "new-refresh",
    });
    mock.onGet("/projects/").reply(200, { results: [] });

    const res = await api.get("/projects/");
    expect(res.status).toBe(200);
    // The new tokens were stored for the next requests.
    expect(window.localStorage.getItem("devsync_access")).toBe("new-access");
    expect(window.localStorage.getItem("devsync_refresh")).toBe("new-refresh");
    // Exactly one refresh call happened — no refresh loop.
    expect(mock.history.post.filter((r) => r.url?.includes("/auth/refresh/"))).toHaveLength(1);
  });

  it("clears the tokens when the refresh token is also rejected", async () => {
    mock.onGet("/projects/").reply(401);
    mock.onPost("/auth/refresh/").reply(401);

    await expect(api.get("/projects/")).rejects.toThrow();
    expect(window.localStorage.getItem("devsync_access")).toBeNull();
    expect(window.localStorage.getItem("devsync_refresh")).toBeNull();
  });
});

describe("apiErrorMessage", () => {
  it("uses the backend's message when present", () => {
    const err = { response: { status: 400, data: { error: { message: "Name is required.", code: "x", details: {} } } } };
    expect(apiErrorMessage(err)).toBe("Name is required.");
  });

  it("explains a 403 in plain words", () => {
    const err = { response: { status: 403, data: { error: { message: "", code: "x", details: {} } } } };
    expect(apiErrorMessage(err)).toBe("You do not have permission to do that.");
  });

  it("says the server could not be reached when there is no response at all", () => {
    expect(apiErrorMessage({})).toBe("Could not reach the server. Is the backend running?");
  });
});
