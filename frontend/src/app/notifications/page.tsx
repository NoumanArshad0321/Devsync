// Phase 5 — notifications page.
// The in-app notification list: task assignments, deadline and
// overdue reminders, project invitations, comment mentions, sprint
// events and high-risk alerts. Each item can be marked read, or all
// at once. Email is best-effort on the server and never shown here
// as a delivery guarantee.
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/app-shell";
import { Button } from "@/components/ui/button";
import { Badge, Card, CardContent, CardHeader, CardTitle, EmptyState, ErrorState, LoadingState } from "@/components/ui/card";
import { apiErrorMessage } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { notificationTypeLabel } from "@/lib/phase5";
import { notificationsApi } from "@/lib/services";
import { formatDate } from "@/lib/utils";
import type { NotificationItem } from "@/lib/types";

export default function NotificationsPage() {
  const { user } = useAuth();
  const [notes, setNotes] = useState<NotificationItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  async function load() {
    setError(null);
    try {
      const page = await notificationsApi.list();
      setNotes(page.results);
    } catch (err) {
      setError(apiErrorMessage(err, "Could not load notifications."));
    }
  }

  useEffect(() => {
    if (user) void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user]);

  const unread = notes.filter((n) => !n.is_read).length;

  async function onRead(note: NotificationItem) {
    setActionError(null);
    try {
      await notificationsApi.markRead(note.id);
      setNotes((prev) => prev.map((n) => (n.id === note.id ? { ...n, is_read: true } : n)));
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not mark the notification as read."));
    }
  }

  async function onReadAll() {
    setActionError(null);
    try {
      await notificationsApi.markAllRead();
      setNotes((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch (err) {
      setActionError(apiErrorMessage(err, "Could not mark all as read."));
    }
  }

  return (
    <AppShell>
      {error ? (
        <ErrorState message={error} onRetry={() => void load()} />
      ) : (
        <>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold">Notifications</h1>
              <p className="mt-1 text-sm text-zinc-500">
                {unread === 0 ? "You are all caught up." : `${unread} unread.`}
              </p>
            </div>
            {unread > 0 && (
              <Button variant="outline" onClick={() => void onReadAll()}>
                Mark all as read
              </Button>
            )}
          </div>
          {actionError && <p className="mt-4 text-sm text-red-600">{actionError}</p>}

          <div className="mt-6 grid gap-3">
            {notes.length === 0 ? (
              <EmptyState
                title="No notifications yet"
                description="You will see task assignments, deadline reminders, mentions, sprint events and high-risk alerts here."
              />
            ) : (
              notes.map((note) => (
                <Card key={note.id} className={note.is_read ? "opacity-70" : undefined}>
                  <CardHeader>
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <CardTitle className="text-base">{note.title}</CardTitle>
                      <Badge color={note.is_read ? "zinc" : "amber"}>
                        {notificationTypeLabel(note.type)}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-zinc-500">{formatDate(note.created_at)}</p>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm">{note.message}</p>
                    <div className="mt-3 flex flex-wrap gap-2">
                      {note.task && note.project && (
                        <Link href={`/projects/${note.project}/tasks/${note.task}`}>
                          <Button variant="outline">Open task</Button>
                        </Link>
                      )}
                      {note.project && !note.task && (
                        <Link href={`/projects/${note.project}`}>
                          <Button variant="outline">Open project</Button>
                        </Link>
                      )}
                      {!note.is_read && (
                        <Button variant="outline" onClick={() => void onRead(note)}>
                          Mark as read
                        </Button>
                      )}
                    </div>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </>
      )}
    </AppShell>
  );
}
