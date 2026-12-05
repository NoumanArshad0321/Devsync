// Phase 3 — task detail page.
// One task, everything about it: status/priority/assignee, estimated vs
// actual hours (actual is read-only — the backend derives it from time
// entries), subtasks, dependencies, comments and time entries.
//
// Editing rules mirror the backend (Phase 2): the project manager may
// edit any field, the assignee may change only the status, anyone else
// sees it read-only. A developer who tries a forbidden edit gets the
// backend's 403 shown, not a silent failure.
"use client";

import { use, useEffect, useState } from "react";
import Link from "next/link";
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
import { projectsApi, tasksApi } from "@/lib/services";
import { formatDate } from "@/lib/utils";
import type { Comment, ProjectMember, SubTask, Task, TaskDependency, TimeEntry } from "@/lib/types";

const editSchema = z.object({
  title: z.string().min(1, "Task title is required."),
  description: z.string().optional(),
  status: z.enum(["backlog", "todo", "in_progress", "in_review", "completed", "blocked"]),
  priority: z.enum(["low", "medium", "high", "critical"]),
  assignee: z.string().optional(),
  estimated_hours: z.string().optional(),
  due_date: z.string().optional(),
});

type EditForm = z.infer<typeof editSchema>;

export default function TaskDetailPage({
  params,
}: {
  params: Promise<{ id: string; taskId: string }>;
}) {
  const { id, taskId } = use(params);
  const projectId = Number(id);
  const taskIdNum = Number(taskId);
  const { user } = useAuth();

  const [task, setTask] = useState<Task | null>(null);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [subtasks, setSubtasks] = useState<SubTask[]>([]);
  const [dependencies, setDependencies] = useState<TaskDependency[]>([]);
  const [comments, setComments] = useState<Comment[]>([]);
  const [timeEntries, setTimeEntries] = useState<TimeEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [commentBody, setCommentBody] = useState("");
  const [subtaskTitle, setSubtaskTitle] = useState("");
  const [timeHours, setTimeHours] = useState("");
  const [timeNote, setTimeNote] = useState("");

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<EditForm>({ resolver: zodResolver(editSchema) });

  async function load() {
    setError(null);
    try {
      const [t, ms, st, deps, cs, te] = await Promise.all([
        tasksApi.get(taskIdNum),
        projectsApi.members(projectId),
        tasksApi.subtasks(taskIdNum),
        tasksApi.dependencies(taskIdNum),
        tasksApi.comments(taskIdNum),
        tasksApi.timeEntries(taskIdNum),
      ]);
      setTask(t);
      setMembers(ms);
      setSubtasks(st);
      setDependencies(deps);
      setComments(cs);
      setTimeEntries(te);
      // Pre-fill the edit form from the server's copy of the task.
      reset({
        title: t.title,
        description: t.description ?? "",
        status: t.status,
        priority: t.priority,
        assignee: t.assignee ? String(t.assignee) : "",
        estimated_hours: t.estimated_hours != null ? String(t.estimated_hours) : "",
        due_date: t.due_date ?? "",
      });
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load this task."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(taskIdNum)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, taskIdNum]);

  const isManager = user ? canManageProject(members, user.id) : false;
  const isAssignee = user ? task?.assignee === user.id : false;
  const canEdit = isManager || isAssignee;

  async function onSave(data: EditForm) {
    if (!task) return;
    setSaveError(null);
    try {
      // Assignees may change status only (backend rule); the form only
      // shows them the status field, and the request only sends status.
      if (isManager) {
        await tasksApi.update(task.id, {
          title: data.title,
          description: data.description ?? "",
          status: data.status,
          priority: data.priority,
          assignee: data.assignee ? Number(data.assignee) : null,
          estimated_hours: data.estimated_hours ? Number(data.estimated_hours) : null,
          due_date: data.due_date || null,
        });
      } else {
        await tasksApi.changeStatus(task.id, data.status);
      }
      await load();
    } catch (err) {
      setSaveError(apiErrorMessage(err, "Could not save the task."));
    }
  }

  async function addComment() {
    if (!commentBody.trim()) return;
    try {
      await tasksApi.addComment(taskIdNum, commentBody.trim());
      setCommentBody("");
      setComments(await tasksApi.comments(taskIdNum));
    } catch (err) {
      setSaveError(apiErrorMessage(err, "Could not add the comment."));
    }
  }

  async function addSubtask() {
    if (!subtaskTitle.trim()) return;
    try {
      await tasksApi.addSubtask(taskIdNum, { title: subtaskTitle.trim() });
      setSubtaskTitle("");
      setSubtasks(await tasksApi.subtasks(taskIdNum));
      const fresh = await tasksApi.get(taskIdNum);
      setTask(fresh);
    } catch (err) {
      setSaveError(apiErrorMessage(err, "Could not add the subtask."));
    }
  }

  async function addTime() {
    const hours = Number(timeHours);
    if (!hours || hours <= 0) return;
    try {
      await tasksApi.addTimeEntry(taskIdNum, {
        hours,
        date: new Date().toISOString().slice(0, 10),
        note: timeNote.trim(),
      });
      setTimeHours("");
      setTimeNote("");
      setTimeEntries(await tasksApi.timeEntries(taskIdNum));
      // Reload the task: actual_hours is derived server-side, so only a
      // fresh fetch shows the new total.
      setTask(await tasksApi.get(taskIdNum));
    } catch (err) {
      setSaveError(apiErrorMessage(err, "Could not log time. Hours must be over 0 and at most 24."));
    }
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !task ? (
        <LoadingState label="Loading task…" />
      ) : (
        <>
          <Link href={`/projects/${projectId}`} className="text-sm font-medium underline">
            ← Back to project
          </Link>
          <h1 className="mt-3 text-2xl font-bold">{task.title}</h1>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <Badge>{task.status.replace("_", " ")}</Badge>
            <Badge>{task.priority}</Badge>
            {task.is_overdue ? <Badge color="red">Overdue</Badge> : null}
            <span className="text-sm text-zinc-500">
              Reporter: {task.reporter_username ?? "—"} · Assignee: {task.assignee_username ?? "Unassigned"}
            </span>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Details</CardTitle>
              </CardHeader>
              <CardContent>
                <dl className="flex flex-col gap-2 text-sm">
                  <div className="flex justify-between"><dt className="text-zinc-500">Due date</dt><dd>{formatDate(task.due_date)}</dd></div>
                  <div className="flex justify-between"><dt className="text-zinc-500">Estimated hours</dt><dd>{task.estimated_hours ?? "—"}</dd></div>
                  <div className="flex justify-between"><dt className="text-zinc-500">Actual hours</dt><dd>{task.actual_hours} (from time entries)</dd></div>
                  <div className="flex justify-between"><dt className="text-zinc-500">Completed</dt><dd>{task.completed_at ? formatDate(task.completed_at) : "—"}</dd></div>
                </dl>
                <p className="mt-4 text-sm text-zinc-600">{task.description || "No description yet."}</p>

                {canEdit ? (
                  <form onSubmit={handleSubmit(onSave)} className="mt-6 flex flex-col gap-4 border-t border-zinc-200 pt-4">
                    <h3 className="text-sm font-semibold">Edit task</h3>
                    {isManager ? (
                      <>
                        <div className="flex flex-col gap-1.5">
                          <Label htmlFor="title">Title</Label>
                          <Input id="title" {...register("title")} />
                          <FieldError message={errors.title?.message} />
                        </div>
                        <div className="flex flex-col gap-1.5">
                          <Label htmlFor="description">Description</Label>
                          <Textarea id="description" {...register("description")} />
                        </div>
                      </>
                    ) : (
                      <p className="text-xs text-zinc-500">
                        As the assignee you can change the status only — other fields are managed by the project manager.
                      </p>
                    )}
                    <div className="grid grid-cols-2 gap-3">
                      <div className="flex flex-col gap-1.5">
                        <Label htmlFor="status">Status</Label>
                        <Select id="status" {...register("status")}>
                          <option value="backlog">Backlog</option>
                          <option value="todo">To Do</option>
                          <option value="in_progress">In Progress</option>
                          <option value="in_review">In Review</option>
                          <option value="completed">Completed</option>
                          <option value="blocked">Blocked</option>
                        </Select>
                      </div>
                      {isManager ? (
                        <div className="flex flex-col gap-1.5">
                          <Label htmlFor="priority">Priority</Label>
                          <Select id="priority" {...register("priority")}>
                            <option value="low">Low</option>
                            <option value="medium">Medium</option>
                            <option value="high">High</option>
                            <option value="critical">Critical</option>
                          </Select>
                        </div>
                      ) : null}
                    </div>
                    {isManager ? (
                      <div className="grid grid-cols-2 gap-3">
                        <div className="flex flex-col gap-1.5">
                          <Label htmlFor="assignee">Assignee</Label>
                          <Select id="assignee" {...register("assignee")}>
                            <option value="">Unassigned</option>
                            {members.map((m) => (
                              <option key={m.id} value={m.user}>{m.username}</option>
                            ))}
                          </Select>
                        </div>
                        <div className="flex flex-col gap-1.5">
                          <Label htmlFor="estimated_hours">Est. hours</Label>
                          <Input id="estimated_hours" type="number" min="0" step="0.5" {...register("estimated_hours")} />
                        </div>
                      </div>
                    ) : null}
                    {saveError ? (
                      <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">{saveError}</p>
                    ) : null}
                    <Button type="submit" disabled={isSubmitting} className="self-start">
                      {isSubmitting ? "Saving…" : "Save changes"}
                    </Button>
                  </form>
                ) : (
                  <p className="mt-6 border-t border-zinc-200 pt-4 text-sm text-zinc-500">
                    You can view this task. Only the project manager or the assignee can change it.
                  </p>
                )}
              </CardContent>
            </Card>

            <div className="flex flex-col gap-6">
              <Card>
                <CardHeader><CardTitle>Subtasks ({subtasks.length})</CardTitle></CardHeader>
                <CardContent>
                  {subtasks.length === 0 ? (
                    <p className="text-sm text-zinc-500">No subtasks yet.</p>
                  ) : (
                    <ul className="flex flex-col gap-2">
                      {subtasks.map((s) => (
                        <li key={s.id} className="flex items-center justify-between text-sm">
                          <span>{s.title}</span>
                          <Badge color="zinc">{s.status.replace("_", " ")}</Badge>
                        </li>
                      ))}
                    </ul>
                  )}
                  {canEdit ? (
                    <div className="mt-4 flex gap-2">
                      <Input
                        aria-label="New subtask title"
                        placeholder="New subtask…"
                        value={subtaskTitle}
                        onChange={(e) => setSubtaskTitle(e.target.value)}
                      />
                      <Button variant="outline" onClick={() => void addSubtask()}>Add</Button>
                    </div>
                  ) : null}
                </CardContent>
              </Card>

              <Card>
                <CardHeader><CardTitle>Dependencies ({dependencies.length})</CardTitle></CardHeader>
                <CardContent>
                  {dependencies.length === 0 ? (
                    <p className="text-sm text-zinc-500">This task has no dependencies.</p>
                  ) : (
                    <ul className="flex flex-col gap-2 text-sm">
                      {dependencies.map((d) => (
                        <li key={d.id}>
                          Depends on <strong>{d.depends_on_title}</strong> ({d.type.replace("_", " ")})
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader><CardTitle>Time entries ({timeEntries.length})</CardTitle></CardHeader>
                <CardContent>
                  {timeEntries.length === 0 ? (
                    <p className="text-sm text-zinc-500">No time logged yet.</p>
                  ) : (
                    <ul className="flex flex-col gap-2 text-sm">
                      {timeEntries.map((t) => (
                        <li key={t.id} className="flex justify-between">
                          <span>{t.username} · {formatDate(t.date)}{t.note ? ` — ${t.note}` : ""}</span>
                          <span className="font-medium">{t.hours}h</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  {canEdit ? (
                    <div className="mt-4 flex gap-2">
                      <Input
                        aria-label="Hours worked"
                        type="number" min="0" step="0.5" placeholder="Hours"
                        value={timeHours} onChange={(e) => setTimeHours(e.target.value)}
                        className="w-24"
                      />
                      <Input
                        aria-label="Time entry note"
                        placeholder="What did you work on?"
                        value={timeNote} onChange={(e) => setTimeNote(e.target.value)}
                      />
                      <Button variant="outline" onClick={() => void addTime()}>Log time</Button>
                    </div>
                  ) : null}
                </CardContent>
              </Card>

              <Card>
                <CardHeader><CardTitle>Comments ({comments.length})</CardTitle></CardHeader>
                <CardContent>
                  {comments.length === 0 ? (
                    <p className="text-sm text-zinc-500">No comments yet.</p>
                  ) : (
                    <ul className="flex flex-col gap-3">
                      {comments.map((c) => (
                        <li key={c.id} className="text-sm">
                          <p className="font-medium">{c.author_username} <span className="font-normal text-zinc-400">{formatDate(c.created_at)}</span></p>
                          <p className="text-zinc-600">{c.body}</p>
                        </li>
                      ))}
                    </ul>
                  )}
                  <div className="mt-4 flex gap-2">
                    <Input
                      aria-label="Write a comment"
                      placeholder="Write a comment…"
                      value={commentBody}
                      onChange={(e) => setCommentBody(e.target.value)}
                    />
                    <Button variant="outline" onClick={() => void addComment()}>Post</Button>
                  </div>
                </CardContent>
              </Card>
            </div>
          </div>
        </>
      )}
    </AppShell>
  );
}
