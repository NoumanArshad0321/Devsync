// Phase 5 — GitHub integration page.
// Connect a repository (token is sent once and never comes back),
// sync activity on demand, and see the timeline of PRs, issues and
// pushes. With nothing connected the page says so and explains how
// to connect — it never shows fake activity. Tasks can also be linked
// to an issue or PR by URL; the backend checks the link against
// GitHub when a token is available.
"use client";

import { use, useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { FieldError, Input, Label, Select } from "@/components/ui/form";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canManageProject } from "@/lib/permissions";
import { githubApi, projectsApi, tasksApi } from "@/lib/services";
import { formatDate } from "@/lib/utils";
import type { GitHubEvent, GitHubLink, GitHubRepository, Project, ProjectMember, Task } from "@/lib/types";

const connectSchema = z.object({
  repo_full_name: z.string().min(1, "Repository is required, e.g. acme/demo."),
  token: z.string().optional(),
});

const linkSchema = z.object({
  task_id: z.string().min(1, "Choose a task."),
  url: z.string().url("Enter a full GitHub issue or PR URL."),
});

export default function GitHubPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const projectId = Number(id);
  const { user } = useAuth();
  const [project, setProject] = useState<Project | null>(null);
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [repos, setRepos] = useState<GitHubRepository[]>([]);
  const [activity, setActivity] = useState<GitHubEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [links, setLinks] = useState<GitHubLink[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [actionNote, setActionNote] = useState<string | null>(null);
  const [showConnect, setShowConnect] = useState(false);
  const [selectedTask, setSelectedTask] = useState("");

  const connectForm = useForm<z.infer<typeof connectSchema>>({
    resolver: zodResolver(connectSchema),
  });
  const linkForm = useForm<z.infer<typeof linkSchema>>({
    resolver: zodResolver(linkSchema),
  });

  const isManager = user ? canManageProject(members, user.id) : false;

  async function load() {
    setError(null);
    try {
      const [p, ms, rs, act, ts] = await Promise.all([
        projectsApi.get(projectId),
        projectsApi.members(projectId),
        githubApi.repos(projectId),
        githubApi.activity(projectId),
        tasksApi.list(projectId),
      ]);
      setProject(p);
      setMembers(ms);
      setRepos(rs);
      setActivity(act.results);
      setConnected(act.connected);
      setTasks(ts);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load GitHub integration."));
    }
  }

  useEffect(() => {
    if (user && Number.isFinite(projectId)) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user, projectId]);

  async function onConnect(data: z.infer<typeof connectSchema>) {
    setActionError(null);
    setActionNote(null);
    try {
      const repo = await githubApi.connect(projectId, {
        repo_full_name: data.repo_full_name,
        token: data.token || undefined,
      });
      setActionNote(
        `Connected to ${repo.repo_full_name}.` +
          (repo.webhook_secret
            ? ` Webhook secret (shown once): ${repo.webhook_secret} — add it in the repo's webhook settings.`
            : ""),
      );
      connectForm.reset();
      setShowConnect(false);
      await load();
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not connect the repository."));
    }
  }

  async function onSync(repo: GitHubRepository) {
    setActionError(null);
    setActionNote(null);
    try {
      const result = await githubApi.sync(projectId, repo.id);
      setActionNote(`Synced ${repo.repo_full_name}: ${result.new_events} new events.`);
      await load();
    } catch (err) {
      setActionError(apiErrorMessage(err, "Sync failed."));
    }
  }

  async function onDisconnect(repo: GitHubRepository) {
    setActionError(null);
    try {
      await githubApi.disconnect(projectId, repo.id);
      await load();
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not disconnect the repository."));
    }
  }

  async function onShowLinks(taskId: string) {
    setSelectedTask(taskId);
    if (!taskId) return;
    try {
      setLinks(await githubApi.taskLinks(Number(taskId)));
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not load task links."));
    }
  }

  async function onLink(data: z.infer<typeof linkSchema>) {
    setActionError(null);
    try {
      await githubApi.linkTask(Number(data.task_id), { url: data.url });
      linkForm.reset();
      await onShowLinks(data.task_id);
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not link the issue or PR."));
    }
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : !project ? (
        <LoadingState label="Loading GitHub integration…" />
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">GitHub — {project.name}</h1>
              <p className="mt-1 text-sm text-zinc-500">
                Connect a repository to see its activity here. Activity is fetched on demand and from webhooks —
                there is no background polling yet.
              </p>
            </div>
            {isManager && (
              <Button onClick={() => setShowConnect((v) => !v)}>
                {showConnect ? "Cancel" : "Connect repository"}
              </Button>
            )}
          </div>
          {actionError && <p className="mt-4 text-sm text-red-600">{actionError}</p>}
          {actionNote && <p className="mt-4 text-sm text-green-700">{actionNote}</p>}

          {showConnect && isManager && (
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>Connect a repository</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={connectForm.handleSubmit(onConnect)} className="grid gap-4">
                  <div>
                    <Label htmlFor="repo_full_name">Repository (owner/name)</Label>
                    <Input id="repo_full_name" {...connectForm.register("repo_full_name")} placeholder="acme/demo" />
                    <FieldError message={connectForm.formState.errors.repo_full_name?.message} />
                  </div>
                  <div>
                    <Label htmlFor="token">Personal access token (optional)</Label>
                    <Input id="token" type="password" {...connectForm.register("token")} placeholder="ghp_…" />
                    <p className="mt-1 text-xs text-zinc-500">
                      The token is stored encrypted and is never shown again. Without a token, the repo is
                      validated as public and activity is limited to what GitHub allows without one.
                    </p>
                  </div>
                  <Button type="submit" disabled={connectForm.formState.isSubmitting}>
                    {connectForm.formState.isSubmitting ? "Connecting…" : "Connect"}
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}

          {repos.length === 0 ? (
            <EmptyState
              title="GitHub is not connected"
              description="No repository is connected to this project yet. A manager can connect one above with the repo name (owner/name) and, for private repos, a personal access token. Until then there is no activity to show."
            />
          ) : (
            <div className="mt-6 grid gap-4">
              {repos.map((repo) => (
                <Card key={repo.id}>
                  <CardHeader>
                    <CardTitle>{repo.repo_full_name}</CardTitle>
                    <p className="mt-1 text-xs text-zinc-500">
                      Default branch: {repo.default_branch}
                      {repo.last_synced_at ? ` · last synced ${formatDate(repo.last_synced_at)}` : " · never synced"}
                    </p>
                  </CardHeader>
                  <CardContent>
                    <div className="flex flex-wrap gap-2">
                      <Button variant="outline" onClick={() => void onSync(repo)}>
                        Sync now
                      </Button>
                      {isManager && (
                        <Button variant="outline" onClick={() => void onDisconnect(repo)}>
                          Disconnect
                        </Button>
                      )}
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}

          {connected && (
            <div className="mt-6">
              <h2 className="text-lg font-semibold">Activity</h2>
              {activity.length === 0 ? (
                <p className="mt-2 text-sm text-zinc-500">
                  No activity yet. Sync a repository or wait for a webhook event.
                </p>
              ) : (
                <ul className="mt-2 space-y-2 text-sm">
                  {activity.map((event) => (
                    <li key={event.id} className="rounded-md border border-zinc-200 p-3">
                      <span className="font-medium">{event.event_type.replace(/_/g, " ")}</span> —{" "}
                      {event.url ? (
                        <a href={event.url} target="_blank" rel="noreferrer" className="hover:underline">
                          {event.title}
                        </a>
                      ) : (
                        event.title
                      )}
                      <span className="block text-xs text-zinc-500">
                        {event.actor}
                        {event.occurred_at ? ` · ${formatDate(event.occurred_at)}` : ""}
                        {event.linked_task ? ` · task #${event.linked_task}` : ""}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          <Card className="mt-6">
            <CardHeader>
              <CardTitle>Link a task to an issue or PR</CardTitle>
            </CardHeader>
            <CardContent>
              <form onSubmit={linkForm.handleSubmit(onLink)} className="grid gap-4">
                <div>
                  <Label htmlFor="task_id">Task</Label>
                  <Select
                    id="task_id"
                    {...linkForm.register("task_id")}
                    onChange={(e) => {
                      linkForm.setValue("task_id", e.target.value);
                      void onShowLinks(e.target.value);
                    }}
                  >
                    <option value="">Choose a task…</option>
                    {tasks.map((t) => (
                      <option key={t.id} value={t.id}>
                        {t.title}
                      </option>
                    ))}
                  </Select>
                  <FieldError message={linkForm.formState.errors.task_id?.message} />
                </div>
                <div>
                  <Label htmlFor="url">Issue or PR URL</Label>
                  <Input id="url" {...linkForm.register("url")} placeholder="https://github.com/acme/demo/pull/7" />
                  <FieldError message={linkForm.formState.errors.url?.message} />
                </div>
                <Button type="submit" disabled={linkForm.formState.isSubmitting}>
                  Link
                </Button>
              </form>
              {selectedTask && links.length > 0 && (
                <ul className="mt-4 space-y-1 text-sm">
                  {links.map((link) => (
                    <li key={link.id}>
                      {link.kind.toUpperCase()} #{link.number} — {link.title} ({link.state})
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        </>
      )}
    </AppShell>
  );
}
