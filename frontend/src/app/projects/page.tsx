// Phase 3 — projects list + create project.
// The "New project" button is shown only to users who are an admin or a
// manager in at least one organisation (see lib/permissions). That is UI
// presentation only: if a developer somehow submits the form, the backend
// returns 403 and the page shows that error instead of pretending it
// worked. A project is created inside the user's first managing
// organisation — multi-organisation choice is a later-phase refinement.
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { FieldError, Input, Label, Textarea } from "@/components/ui/form";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { canCreateProject } from "@/lib/permissions";
import { organizationsApi, projectsApi } from "@/lib/services";
import type { Organization, OrganizationMember, Project } from "@/lib/types";

const projectSchema = z.object({
  name: z.string().min(1, "Project name is required."),
  description: z.string().optional(),
});

type ProjectForm = z.infer<typeof projectSchema>;

export default function ProjectsPage() {
  const { user } = useAuth();
  const [projects, setProjects] = useState<Project[] | null>(null);
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [memberships, setMemberships] = useState<OrganizationMember[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ProjectForm>({ resolver: zodResolver(projectSchema) });

  async function load() {
    setError(null);
    try {
      const [ps, os] = await Promise.all([projectsApi.list(), organizationsApi.list()]);
      setProjects(ps);
      setOrgs(os);
      const allMembers = (
        await Promise.all(os.map((o) => organizationsApi.members(o.id)))
      ).flat();
      setMemberships(allMembers);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load projects."));
    }
  }

  useEffect(() => {
    if (user) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  // The first organisation where the user may create projects.
  const managingOrg = orgs.find((o) =>
    memberships.some(
      (m) => m.organization === o.id && (m.role === "admin" || m.role === "manager"),
    ),
  );

  async function onCreate(data: ProjectForm) {
    if (!managingOrg) return;
    setFormError(null);
    try {
      await projectsApi.create({
        organization: managingOrg.id,
        name: data.name,
        description: data.description ?? "",
        status: "planning",
      });
      reset();
      setShowForm(false);
      await load();
    } catch (err) {
      // A 403 here means the backend disagreed with the UI's role check —
      // show it honestly instead of hiding the failure.
      setFormError(apiErrorMessage(err, "Could not create the project."));
    }
  }

  return (
    <AppShell>
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Projects</h1>
          <p className="mt-1 text-sm text-zinc-500">Projects you are a member of.</p>
        </div>
        {canCreateProject(memberships) && managingOrg ? (
          <Button onClick={() => setShowForm((v) => !v)}>
            {showForm ? "Cancel" : "New project"}
          </Button>
        ) : null}
      </div>

      {showForm && managingOrg ? (
        <Card className="mt-6">
          <CardHeader>
            <CardTitle>Create a project</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onCreate)} className="flex flex-col gap-4">
              <p className="text-xs text-zinc-500">
                Creating in organisation: <strong>{managingOrg.name}</strong>
              </p>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="name">Project name</Label>
                <Input id="name" {...register("name")} />
                <FieldError message={errors.name?.message} />
              </div>
              <div className="flex flex-col gap-1.5">
                <Label htmlFor="description">Description</Label>
                <Textarea id="description" {...register("description")} />
              </div>
              {formError ? (
                <p role="alert" className="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700">
                  {formError}
                </p>
              ) : null}
              <Button type="submit" disabled={isSubmitting} className="self-start">
                {isSubmitting ? "Creating…" : "Create project"}
              </Button>
            </form>
          </CardContent>
        </Card>
      ) : null}

      {error ? (
        <div className="mt-6">
          <ErrorState message={error} onRetry={() => void load()} />
        </div>
      ) : projects === null ? (
        <LoadingState label="Loading projects…" />
      ) : projects.length === 0 ? (
        <div className="mt-6">
          <EmptyState
            title="No projects yet"
            description={
              canCreateProject(memberships)
                ? "Create your first project to get started."
                : "You are not a member of any project yet. A project manager needs to add you."
            }
          />
        </div>
      ) : (
        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          {projects.map((project) => (
            <Card key={project.id}>
              <CardHeader>
                <div className="flex items-start justify-between gap-2">
                  <CardTitle>
                    <Link href={`/projects/${project.id}`} className="hover:underline">
                      {project.name}
                    </Link>
                  </CardTitle>
                  <Badge>{project.status.replace("_", " ")}</Badge>
                </div>
              </CardHeader>
              <CardContent>
                <p className="line-clamp-2 text-sm text-zinc-500">
                  {project.description || "No description yet."}
                </p>
                <p className="mt-3 text-sm text-zinc-500">
                  {project.progress_percent}% complete · {project.member_count} member
                  {project.member_count === 1 ? "" : "s"}
                </p>
                <div className="mt-3 h-2 overflow-hidden rounded-full bg-zinc-100">
                  <div className="h-full bg-zinc-900" style={{ width: `${project.progress_percent}%` }} />
                </div>
                <div className="mt-4 flex gap-2">
                  <Link href={`/projects/${project.id}`}>
                    <Button variant="outline" size="sm">
                      Details
                    </Button>
                  </Link>
                  <Link href={`/projects/${project.id}/board`}>
                    <Button variant="outline" size="sm">
                      Board
                    </Button>
                  </Link>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </AppShell>
  );
}
