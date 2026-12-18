"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { MessageSquare, PlusCircle, Sparkles } from "lucide-react";
import { apiRequest } from "@/services/api";
import { formatDateTime } from "@/lib/utils";
import type { EmployeeRequest } from "@/types";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  StatusBadge,
} from "@/components/ui/primitives";

export default function MyRequestsPage() {
  const [requests, setRequests] = useState<EmployeeRequest[]>([]);
  const [selected, setSelected] = useState<EmployeeRequest | null>(null);
  const [commentText, setCommentText] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const data = await apiRequest<EmployeeRequest[]>("/requests?mine_only=true");
      setRequests(data);
      if (selected) {
        const updated = data.find((r) => r.id === selected.id) || null;
        setSelected(updated);
      } else if (data.length > 0) {
        setSelected(data[0]);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected?.ticket || !commentText.trim()) return;
    await apiRequest(`/tickets/${selected.ticket.id}/comments`, {
      method: "POST",
      body: JSON.stringify({ body: commentText.trim(), is_internal: false }),
    });
    setCommentText("");
    await load();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">My Requests</h1>
          <p className="text-sm text-muted-foreground">
            Track AI-routed requests, ticket progress, and department comments.
          </p>
        </div>
        <Link href="/requests/new">
          <Button>
            <PlusCircle className="h-4 w-4" />
            New Request
          </Button>
        </Link>
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Submitted Requests ({requests.length})</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {loading ? (
              <p className="text-xs text-muted-foreground">Loading requests...</p>
            ) : requests.length === 0 ? (
              <p className="text-xs text-muted-foreground">You haven&apos;t submitted any requests yet.</p>
            ) : (
              requests.map((r) => (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => setSelected(r)}
                  className={`w-full rounded-lg border p-3 text-left text-xs transition-colors ${
                    selected?.id === r.id
                      ? "border-primary bg-primary/5"
                      : "border-border hover:bg-accent/50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">{r.ticket?.ticket_number || r.request_number}</span>
                    <StatusBadge status={r.status} />
                  </div>
                  <p className="mt-1 line-clamp-2 font-medium">{r.title}</p>
                  <p className="mt-1 text-muted-foreground">
                    {r.department_name} · {r.category} · {r.priority}
                  </p>
                </button>
              ))
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-3">
          {selected ? (
            <>
              <CardHeader>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <CardTitle>{selected.title}</CardTitle>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {selected.request_number} · Ticket {selected.ticket?.ticket_number} · Created{" "}
                      {formatDateTime(selected.created_at)}
                    </p>
                  </div>
                  <StatusBadge status={selected.status} />
                </div>
              </CardHeader>
              <CardContent className="space-y-4 text-sm">
                <div className="rounded-lg border border-border bg-muted/40 p-3">
                  <div className="text-xs font-semibold text-muted-foreground">Original Request</div>
                  <p className="mt-1">{selected.raw_message}</p>
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="rounded-lg border border-border p-3 text-xs">
                    <div className="flex items-center gap-1.5 font-semibold text-primary">
                      <Sparkles className="h-3.5 w-3.5" />
                      AI Classification
                    </div>
                    <p className="mt-1">
                      Department: <span className="font-medium">{selected.department_name}</span>
                    </p>
                    <p>
                      Category: <span className="font-medium">{selected.category}</span>
                    </p>
                    <p>
                      Approval Required:{" "}
                      <span className="font-medium">{selected.requires_approval ? "Yes" : "No"}</span>
                    </p>
                    {selected.ai_reason && (
                      <p className="mt-1 text-muted-foreground">{selected.ai_reason}</p>
                    )}
                  </div>
                  <div className="rounded-lg border border-border p-3 text-xs">
                    <div className="font-semibold">Ticket Tracking</div>
                    <p className="mt-1">Priority: {selected.priority}</p>
                    <p>Assigned To: {selected.ticket?.assigned_to_name || "Department Queue"}</p>
                    <p>SLA Due: {formatDateTime(selected.ticket?.due_at)}</p>
                    {selected.ticket?.resolution_notes && (
                      <p className="mt-1 text-emerald-700 dark:text-emerald-300">
                        Resolution: {selected.ticket.resolution_notes}
                      </p>
                    )}
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center gap-1.5 text-xs font-semibold">
                    <MessageSquare className="h-3.5 w-3.5" />
                    Activity & Comments ({selected.ticket?.comments.length || 0})
                  </div>
                  <div className="max-h-48 space-y-2 overflow-y-auto">
                    {(selected.ticket?.comments || []).map((c) => (
                      <div key={c.id} className="rounded-lg border border-border p-2.5 text-xs">
                        <div className="flex justify-between font-medium">
                          <span>{c.author_name || "Staff"}</span>
                          <span className="text-muted-foreground">{formatDateTime(c.created_at)}</span>
                        </div>
                        <p className="mt-1">{c.body}</p>
                      </div>
                    ))}
                  </div>
                  <form onSubmit={handleComment} className="flex gap-2">
                    <Input
                      value={commentText}
                      onChange={(e) => setCommentText(e.target.value)}
                      placeholder="Add a follow-up comment..."
                    />
                    <Button type="submit" size="sm">
                      Send
                    </Button>
                  </form>
                </div>
              </CardContent>
            </>
          ) : (
            <CardContent className="p-8 text-center text-sm text-muted-foreground">
              Select a request to inspect its routing and ticket updates.
            </CardContent>
          )}
        </Card>
      </div>
    </div>
  );
}
