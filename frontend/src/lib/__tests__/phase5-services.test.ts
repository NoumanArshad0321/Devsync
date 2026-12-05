// Phase 5 — tests for the Phase 5 API service wrappers
// (lib/services.ts). These prove the frontend calls the right
// endpoints with the right method and body — in particular that
// plan-ai is a POST that returns a draft (it does not create a
// sprint) and that approval is a separate POST.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import MockAdapter from "axios-mock-adapter";
import { api } from "@/lib/api";
import { githubApi, notificationsApi, reportsApi, sprintsApi } from "@/lib/services";

describe("sprintsApi", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
  });

  afterEach(() => {
    mock.restore();
  });

  it("creates a sprint under its project", async () => {
    mock.onPost("/projects/2/sprints/").reply(201, { id: 1, name: "Sprint 1" });
    const sprint = await sprintsApi.create(2, { name: "Sprint 1", status: "planned" });
    expect(sprint.id).toBe(1);
    expect(JSON.parse(mock.history.post[0].data)).toMatchObject({ name: "Sprint 1" });
  });

  it("fetches a sprint report from the flat /sprints/{id}/report/ route", async () => {
    mock.onGet("/sprints/1/report/").reply(200, { total_tasks: 4, completed_tasks: 1 });
    const report = await sprintsApi.report(1);
    expect(report.total_tasks).toBe(4);
    expect(report.completed_tasks).toBe(1);
  });

  it("POSTs plan-ai and returns the draft (no sprint is created)", async () => {
    mock.onPost("/projects/2/sprints/plan-ai/").reply(201, {
      id: 7, source: "rule", status: "draft", sprint: null,
      plan_json: { objectives: [], assignments: [], blockers: [], dropped: [] },
    });
    const plan = await sprintsApi.planAi(2, { duration_days: 14, goals: "Ship it" });
    expect(plan.source).toBe("rule");
    expect(plan.status).toBe("draft");
    expect(plan.sprint).toBeNull();
    expect(JSON.parse(mock.history.post[0].data)).toEqual({ duration_days: 14, goals: "Ship it" });
  });

  it("approves a plan through its own endpoint", async () => {
    mock.onPost("/sprint-plans/7/approve/").reply(200, { id: 7, status: "approved", sprint: 3 });
    const plan = await sprintsApi.approvePlan(7, "Sprint 1");
    expect(plan.status).toBe("approved");
    expect(plan.sprint).toBe(3);
  });
});

describe("githubApi", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
  });

  afterEach(() => {
    mock.restore();
  });

  it("connects a repo by posting its name and token once", async () => {
    mock.onPost("/projects/2/github/connect/").reply(201, {
      id: 1, repo_full_name: "acme/demo", default_branch: "main",
    });
    const repo = await githubApi.connect(2, { repo_full_name: "acme/demo", token: "ghp_x" });
    expect(repo.repo_full_name).toBe("acme/demo");
    // The token is sent in the request, but the response carries no
    // token back — the UI must never display one.
    expect("token" in repo).toBe(false);
    expect("token_encrypted" in repo).toBe(false);
  });

  it("syncs a repo on demand", async () => {
    mock.onPost("/projects/2/github/repos/1/sync/").reply(200, { new_events: 2, total_events: 2 });
    const result = await githubApi.sync(2, 1);
    expect(result.new_events).toBe(2);
  });
});

describe("notificationsApi", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
  });

  afterEach(() => {
    mock.restore();
  });

  it("marks all notifications as read", async () => {
    mock.onPost("/notifications/read-all/").reply(200, { marked_read: 3 });
    const result = await notificationsApi.markAllRead();
    expect(result.marked_read).toBe(3);
  });

  it("fetches only unread notifications for the badge count", async () => {
    mock.onGet("/notifications/").reply(200, { count: 2, results: [] });
    const count = await notificationsApi.unreadCount();
    expect(count).toBe(2);
    expect(mock.history.get[0].params).toEqual({ is_read: false });
  });
});

describe("reportsApi", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
  });

  afterEach(() => {
    mock.restore();
  });

  it("generates a report for the project", async () => {
    mock.onPost("/projects/2/reports/").reply(201, { id: 4, project: 2, risk_assessment: 9 });
    const report = await reportsApi.generate(2);
    expect(report.id).toBe(4);
    expect(report.risk_assessment).toBe(9);
  });
});
