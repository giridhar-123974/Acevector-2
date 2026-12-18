"use client";

import React, { useEffect, useState } from "react";
import { Bell, CheckCheck } from "lucide-react";
import { apiRequest } from "@/services/api";
import { formatDateTime } from "@/lib/utils";
import type { NotificationItem } from "@/types";
import { Button, Card, CardContent, CardHeader, CardTitle, StatusBadge } from "@/components/ui/primitives";

interface Prefs {
  in_app_enabled: boolean;
  email_enabled: boolean;
  notify_on_assignment: boolean;
  notify_on_approval: boolean;
  notify_on_status_change: boolean;
  notify_on_overdue: boolean;
  notify_on_onboarding: boolean;
}

export default function NotificationsPage() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [prefs, setPrefs] = useState<Prefs | null>(null);

  const load = async () => {
    const [list, p] = await Promise.all([
      apiRequest<NotificationItem[]>("/notifications"),
      apiRequest<Prefs>("/notifications/preferences"),
    ]);
    setItems(list);
    setPrefs(p);
  };

  useEffect(() => {
    load();
  }, []);

  const markRead = async (id: number) => {
    await apiRequest(`/notifications/${id}/read`, { method: "POST" });
    await load();
  };

  const markAllRead = async () => {
    await apiRequest("/notifications/read-all", { method: "POST" });
    await load();
  };

  const togglePref = async (key: keyof Prefs) => {
    if (!prefs) return;
    const updated = await apiRequest<Prefs>("/notifications/preferences", {
      method: "PATCH",
      body: JSON.stringify({ [key]: !prefs[key] }),
    });
    setPrefs(updated);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Notifications</h1>
          <p className="text-sm text-muted-foreground">
            Real-time workflow updates, approvals, assignments, and onboarding reminders.
          </p>
        </div>
        <Button variant="outline" size="sm" onClick={markAllRead}>
          <CheckCheck className="h-4 w-4" />
          Mark All Read
        </Button>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Bell className="h-4 w-4 text-primary" />
              Recent Alerts ({items.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {items.length === 0 ? (
              <p className="text-xs text-muted-foreground">No notifications yet.</p>
            ) : (
              items.map((n) => (
                <div
                  key={n.id}
                  className={`rounded-lg border p-3 text-xs ${
                    n.is_read ? "border-border bg-card" : "border-primary/30 bg-primary/5"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">{n.title}</span>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={n.is_read ? "Read" : "Unread"} />
                      {!n.is_read && (
                        <Button size="sm" variant="ghost" onClick={() => markRead(n.id)}>
                          Mark read
                        </Button>
                      )}
                    </div>
                  </div>
                  <p className="mt-1 text-muted-foreground">{n.message}</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    {formatDateTime(n.created_at)} · Email: {n.email_delivery_status}
                  </p>
                </div>
              ))
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Notification Preferences</CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {prefs &&
              (
                [
                  ["in_app_enabled", "In-app notifications"],
                  ["email_enabled", "Email notifications"],
                  ["notify_on_assignment", "Ticket assignments"],
                  ["notify_on_approval", "Approval requests & decisions"],
                  ["notify_on_status_change", "Ticket status updates"],
                  ["notify_on_overdue", "Overdue SLA reminders"],
                  ["notify_on_onboarding", "Onboarding tasks & updates"],
                ] as [keyof Prefs, string][]
              ).map(([key, label]) => (
                <label key={key} className="flex items-center justify-between rounded-lg border border-border p-2.5">
                  <span>{label}</span>
                  <input
                    type="checkbox"
                    checked={prefs[key]}
                    onChange={() => togglePref(key)}
                    className="h-4 w-4 accent-primary"
                  />
                </label>
              ))}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
