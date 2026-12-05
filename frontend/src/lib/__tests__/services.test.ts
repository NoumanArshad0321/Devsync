// Phase 3 — tests for the API service wrappers (lib/services.ts).
// These prove the frontend calls the right Phase 2 endpoints with the
// right method and body — in particular that a Kanban move uses
// PATCH /tasks/{id}/status/ (the audited endpoint), not a generic PATCH.
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import MockAdapter from "axios-mock-adapter";
import { api } from "@/lib/api";
import { projectsApi, tasksApi } from "@/lib/services";

describe("tasksApi.changeStatus", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
  });

  afterEach(() => {
    mock.restore();
  });

  it("PATCHes /tasks/{id}/status/ with the new status", async () => {
    mock.onPatch("/tasks/5/status/").reply(200, { id: 5, status: "in_progress" });
    const task = await tasksApi.changeStatus(5, "in_progress");
    expect(task.status).toBe("in_progress");
    expect(mock.history.patch).toHaveLength(1);
    expect(JSON.parse(mock.history.patch[0].data)).toEqual({ status: "in_progress" });
  });

  it("creates a task under its project", async () => {
    mock.onPost("/projects/2/tasks/").reply(201, { id: 9, title: "New task" });
    const task = await tasksApi.create(2, { title: "New task", priority: "high" });
    expect(task.id).toBe(9);
    expect(JSON.parse(mock.history.post[0].data).priority).toBe("high");
  });
});

describe("projectsApi.create", () => {
  let mock: MockAdapter;

  beforeEach(() => {
    mock = new MockAdapter(api);
  });

  afterEach(() => {
    mock.restore();
  });

  it("POSTs to /projects/ with the organisation and name", async () => {
    mock.onPost("/projects/").reply(201, { id: 3, name: "Website Redesign" });
    const project = await projectsApi.create({ organization: 1, name: "Website Redesign" });
    expect(project.id).toBe(3);
    expect(JSON.parse(mock.history.post[0].data)).toMatchObject({
      organization: 1,
      name: "Website Redesign",
    });
  });
});
