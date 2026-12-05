// Phase 4 — tests for the intelligence service wrappers (lib/services.ts).
// These prove the frontend calls the right Phase 4 endpoints: risk
// analysis posts to /risk/analyze/, recommendations post to
// /workload/recommend/, and approval posts to the recommendation's
// approve action — the only call that creates an assignment.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import MockAdapter from "axios-mock-adapter";
import { api } from "@/lib/api";
import { requirementsApi, riskApi, workloadApi } from "@/lib/services";

describe("riskApi", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
  });

  afterEach(() => {
    mock.restore();
  });

  it("POSTs an analysis and GETs the latest assessment", async () => {
    mock.onPost("/projects/2/risk/analyze/").reply(201, { id: 1, score: 38, category: "medium" });
    const created = await riskApi.analyze(2);
    expect(created.score).toBe(38);
    mock.onGet("/projects/2/risk/latest/").reply(200, { id: 1, score: 38, category: "medium" });
    const latest = await riskApi.latest(2);
    expect((latest as { score: number }).score).toBe(38);
  });
});

describe("requirementsApi", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
  });

  afterEach(() => {
    mock.restore();
  });

  it("creates a requirement and links a task", async () => {
    mock.onPost("/projects/2/requirements/").reply(201, { id: 7, req_id: "REQ-001" });
    const req = await requirementsApi.create(2, { title: "Log in" });
    expect(req.req_id).toBe("REQ-001");
    mock.onPost("/projects/2/requirements/7/link-task/").reply(201, { id: 1, task: 5 });
    await requirementsApi.linkTask(2, 7, 5);
    expect(JSON.parse(mock.history.post[1].data)).toEqual({ task_id: 5 });
  });

  it("fetches the traceability matrix", async () => {
    mock.onGet("/projects/2/traceability/").reply(200, {
      summary: { total_requirements: 4, completion_percent: 25 },
      matrix: [],
    });
    const trace = await requirementsApi.traceability(2);
    expect(trace.summary.completion_percent).toBe(25);
  });
});

describe("workloadApi", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
  });

  afterEach(() => {
    mock.restore();
  });

  it("recommends for a task and approves the recommendation", async () => {
    mock.onPost("/projects/2/workload/recommend/").reply(201, {
      recommendations: [{ id: 3, recommended_username: "developer2", status: "pending" }],
      excluded: [],
    });
    const res = await workloadApi.recommend(2, { task_id: 9 });
    expect(res.recommendations[0].recommended_username).toBe("developer2");
    expect(JSON.parse(mock.history.post[0].data)).toEqual({ task_id: 9 });
    mock.onPost("/workload-recommendations/3/approve/").reply(200, { id: 3, status: "approved" });
    const approved = await workloadApi.approve(3);
    expect(approved.status).toBe("approved");
  });
});
