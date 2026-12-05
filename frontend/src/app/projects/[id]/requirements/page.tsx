// Phase 4 — requirements + traceability page.
// Shows the traceability matrix (one row per requirement, its linked
// tasks inline), the summary counts from GET /traceability/, and flags
// orphan requirements — ones with no linked task — in red, because
// that is work nobody has planned yet. Managers can create/edit
// requirements and link/unlink tasks; developers read only.
"use client";

import { use, useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { FieldError, Input, Label, Select, Textarea } from "@/components/ui/form";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canManageProject } from "@/lib/permissions";
import { projectsApi, requirementsApi, tasksApi } from "@/lib/services";
import type { ProjectMember, Requirement, Task, TraceabilityResponse } from "@/lib/types";

const reqSchema = z.object({
  title: z.string().min(1, "Title is required."),
  description: z.string().optional(),
  type: z.enum(["functional", "non_functional"]),
  priority: z.enum(["low", "medium", "high", "critical"]),
  status: z.enum(["draft", "approved", "implemented", "verified", "deferred"]),
  source: z.string().optional(),
});

type ReqForm = z.infer<typeof reqSchema>;

export default function RequirementsPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [requirements, setRequirements] = useState<Requirement[]>([]);
  const [traceability, setTraceability] = useState<TraceabilityResponse | null>(null);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [linkTaskId, setLinkTaskId] = useState<Record<number, string>>({});

  const {
    register, handleSubmit, reset,
    formState: { errors, isSubmitting },
  } = useForm<ReqForm>({
    resolver: zodResolver(reqSchema),
    defaultValues: { type: "functional", priority: "medium", status: "draft" },
  });

  async function load() {
    setError(null);
    try {
      const [reqs, trace, ts, ms] = await Promise.all([
        requirementsApi.list(projectId),
        requirementsApi.traceability(projectId),
        tasksApi.list(projectId),
        projectsApi.members(projectId),
      ]);
      setRequirements(reqs);
      setTraceability(trace);
      setTasks(ts);
      setMembers(ms);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load requirements."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId]);

  const isManager = user ? canManageProject(members, user.id) : false;

  function startCreate() {
    setEditingId(null);
    reset({ type: "functional", priority: "medium", status: "draft", title: "", description: "", source: "" });
    setShowForm(true);
  }

  function startEdit(req: Requirement) {
    setEditingId(req.id);
    reset({
      title: req.title, description: req.description ?? "", type: req.type,
      priority: req.priority, status: req.status, source: req.source ?? "",
    });
    setShowForm(true);
  }

  async function onSubmit(data: ReqForm) {
    setFormError(null);
    try {
      if (editingId) {
        await requirementsApi.update(projectId, editingId, data);
      } else {
        await requirementsApi.create(projectId, data);
      }
      setShowForm(false);
      setEditingId(null);
      await load();
    } catch (err) {
      setFormError(apiErrorMessage(err, "Could not save the requirement."));
    }
  }

  async function onLink(reqId: number) {
    const taskId = Number(linkTaskId[reqId]);
    if (!taskId) return;
    try {
      await requirementsApi.linkTask(projectId, reqId, taskId);
      await load();
    } catch (err) {
      setFormError(apiErrorMessage(err, "Could not link that task."));
    }
  }

  async function onUnlink(reqId: number, taskId: number) {
    try {
      await requirementsApi.unlinkTask(projectId, reqId, taskId);
      await load();
    } catch (err) {
      setFormError(apiErrorMessage(err, "Could not unlink that task."));
    }
  }

  const summary = traceability?.summary;

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !traceability ? (
        <LoadingState label="Loading requirements…" />
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">Requirements</h1>
              <p className="mt-1 text-sm text-zinc-500">
                What the software must do — and which tasks implement each requirement.
              </p>
            </div>
            {isManager ? <Button onClick={startCreate}>New requirement</Button> : null}
          </div>

          <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
            {[
              { label: "Total", value: summary?.total_requirements ?? 0 },
              { label: "Implemented", value: summary?.implemented_requirements ?? 0 },
              { label: "Pending", value: summary?.pending_requirements ?? 0 },
              { label: "Without tasks", value: summary?.requirements_without_tasks ?? 0 },
              { label: "Complete", value: `${summary?.completion_percent ?? 0}%` },
            ].map(({ label, value }) => (
              <Card key={label}>
                <CardHeader><CardTitle className="text-sm font-medium text-zinc-500">{label}</CardTitle></CardHeader>
                <CardContent><p className="text-3xl font-bold">{value}</p></CardContent>
              </Card>
            ))}
          </div>

          {(summary?.requirements_without_tasks ?? 0) > 0 ? (
            <p role="alert" className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
              {summary?.requirements_without_tasks} requirement(s) have no linked task:{" "}
              {summary?.orphan_req_ids.join(", ")}. Nobody has planned this work yet.
            </p>
          ) : null}
          {formError ? (
            <p role="alert" className="mt-4 rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{formError}</p>
          ) : null}

          {showForm && isManager ? (
            <Card className="mt-6">
              <CardContent className="pt-5">
                <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4">
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="title">Title</Label>
                    <Input id="title" {...register("title")} />
                    <FieldError message={errors.title?.message} />
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <Label htmlFor="description">Description</Label>
                    <Textarea id="description" {...register("description")} />
                  </div>
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="type">Type</Label>
                      <Select id="type" {...register("type")}>
                        <option value="functional">Functional</option>
                        <option value="non_functional">Non-functional</option>
                      </Select>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="priority">Priority</Label>
                      <Select id="priority" {...register("priority")}>
                        <option value="low">Low</option>
                        <option value="medium">Medium</option>
                        <option value="high">High</option>
                        <option value="critical">Critical</option>
                      </Select>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="status">Status</Label>
                      <Select id="status" {...register("status")}>
                        <option value="draft">Draft</option>
                        <option value="approved">Approved</option>
                        <option value="implemented">Implemented</option>
                        <option value="verified">Verified</option>
                        <option value="deferred">Deferred</option>
                      </Select>
                    </div>
                    <div className="flex flex-col gap-1.5">
                      <Label htmlFor="source">Source</Label>
                      <Input id="source" placeholder="e.g. SRS §3.2" {...register("source")} />
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Button type="submit" disabled={isSubmitting}>
                      {isSubmitting ? "Saving…" : editingId ? "Save changes" : "Create requirement"}
                    </Button>
                    <Button type="button" variant="outline" onClick={() => setShowForm(false)}>Cancel</Button>
                  </div>
                </form>
              </CardContent>
            </Card>
          ) : null}

          <h2 className="mt-8 text-lg font-semibold">Traceability matrix ({requirements.length})</h2>
          {requirements.length === 0 ? (
            <div className="mt-4">
              <EmptyState title="No requirements yet" description="Create your first requirement to start tracing work back to the spec." />
            </div>
          ) : (
            <div className="mt-4 flex flex-col gap-3">
              {requirements.map((req) => (
                <Card key={req.id}>
                  <CardContent className="pt-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <p className="text-sm font-semibold">
                        {req.req_id} — {req.title}
                        <span className="ml-2 text-xs font-normal text-zinc-400">v{req.version}</span>
                      </p>
                      <span className="flex items-center gap-2">
                        {req.is_orphan ? <Badge color="red">No linked task</Badge> : null}
                        <Badge color={req.is_implemented ? "green" : "zinc"}>{req.status}</Badge>
                        <Badge>{req.type.replace("_", " ")}</Badge>
                        <Badge>{req.priority}</Badge>
                        {isManager ? (
                          <Button variant="outline" onClick={() => startEdit(req)}>Edit</Button>
                        ) : null}
                      </span>
                    </div>
                    {req.description ? <p className="mt-1 text-sm text-zinc-500">{req.description}</p> : null}
                    <div className="mt-3">
                      <p className="text-xs font-medium text-zinc-500">Linked tasks ({req.linked_tasks.length})</p>
                      {req.linked_tasks.length === 0 ? (
                        <p className="mt-1 text-sm text-zinc-500">None yet.</p>
                      ) : (
                        <ul className="mt-1 flex flex-col gap-1">
                          {req.linked_tasks.map((t) => (
                            <li key={t.id} className="flex items-center justify-between text-sm">
                              <span>{t.title} <span className="text-zinc-400">({t.status.replace("_", " ")})</span></span>
                              {isManager ? (
                                <Button variant="outline" onClick={() => void onUnlink(req.id, t.id)}>Unlink</Button>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      )}
                      {isManager && tasks.length > 0 ? (
                        <div className="mt-3 flex gap-2">
                          <Select
                            aria-label={`Link a task to ${req.req_id}`}
                            value={linkTaskId[req.id] ?? ""}
                            onChange={(e) => setLinkTaskId((prev) => ({ ...prev, [req.id]: e.target.value }))}
                          >
                            <option value="">Link a task…</option>
                            {tasks
                              .filter((t) => !req.linked_tasks.some((lt) => lt.id === t.id))
                              .map((t) => (
                                <option key={t.id} value={t.id}>{t.title}</option>
                              ))}
                          </Select>
                          <Button variant="outline" onClick={() => void onLink(req.id)}>Link</Button>
                        </div>
                      ) : null}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </>
      )}
    </AppShell>
  );
}
