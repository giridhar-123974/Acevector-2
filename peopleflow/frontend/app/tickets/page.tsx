"use client";

import React, { useEffect, useState } from "react";
import { Paperclip, RefreshCw, Search } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDateTime } from "@/lib/utils";
import type { Department, Ticket } from "@/types";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Select,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";

const STATUSES = [
  "Submitted",
  "Under Review",
  "Pending Approval",
  "Approved",
  "Rejected",
  "Assigned",
  "In Progress",
  "Waiting for Employee",
  "Resolved",
  "Closed",
];

export default function DepartmentTicketsPage() {
  const { hasPermission } = useAuth();
  const canUpdate = hasPermission("tickets:update");
  const canOverride = hasPermission("requests:classify_override");

  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [selected, setSelected] = useState<Ticket | null>(null);

  // Filters
  const [deptFilter, setDeptFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [search, setSearch] = useState("");

  // Edit controls
  const [nextStatus, setNextStatus] = useState("");
  const [resNotes, setResNotes] = useState("");
  const [commentBody, setCommentBody] = useState("");
  const [isInternal, setIsInternal] = useState(false);

  const loadData = async () => {
    const params = new URLSearchParams();
    if (deptFilter) params.set("department_id", deptFilter);
    if (statusFilter) params.set("status", statusFilter);
    if (priorityFilter) params.set("priority", priorityFilter);
    if (search.trim()) params.set("search", search.trim());

    const [tcks, depts] = await Promise.all([
      apiRequest<Ticket[]>(`/tickets?${params.toString()}`),
      apiRequest<Department[]>("/departments"),
    ]);
    setTickets(tcks);
    setDepartments(depts);
    if (selected) {
      const fresh = tcks.find((t) => t.id === selected.id) || null;
      setSelected(fresh);
      if (fresh) {
        setNextStatus(fresh.status);
        setResNotes(fresh.resolution_notes || "");
      }
    } else if (tcks.length > 0) {
      setSelected(tcks[0]);
      setNextStatus(tcks[0].status);
      setResNotes(tcks[0].resolution_notes || "");
    }
  };

  useEffect(() => {
    loadData();
  }, [deptFilter, statusFilter, priorityFilter]);

  const handleSelect = (t: Ticket) => {
    setSelected(t);
    setNextStatus(t.status);
    setResNotes(t.resolution_notes || "");
  };

  const handleUpdateTicket = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    await apiRequest(`/tickets/${selected.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        status: nextStatus,
        resolution_notes: resNotes || undefined,
      }),
    });
    await loadData();
  };

  const handleReclassify = async () => {
    if (!selected) return;
    const newDept = window.prompt(
      "Re-route to department (HR, IT, Admin, Finance, Payroll, Learning and Development):",
      selected.department_name || "HR"
    );
    if (!newDept) return;
    const reason = window.prompt("Correction reason:", "Manual department correction by staff.");
    if (!reason) return;
    await apiRequest(`/requests/${selected.request_id}/reclassify`, {
      method: "POST",
      body: JSON.stringify({ department: newDept, reason }),
    });
    await loadData();
  };

  const handleAddComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !commentBody.trim()) return;
    await apiRequest(`/tickets/${selected.id}/comments`, {
      method: "POST",
      body: JSON.stringify({ body: commentBody.trim(), is_internal: isInternal }),
    });
    setCommentBody("");
    await loadData();
  };

  const handleUploadAttachment = async (file: File) => {
    if (!selected) return;
    const form = new FormData();
    form.append("file", file);
    await apiRequest(`/tickets/${selected.id}/attachments`, { method: "POST", body: form });
    await loadData();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Department Ticket Queue</h1>
        <p className="text-sm text-muted-foreground">
          Filter, update, resolve, or re-route tickets within your authorized department scope.
        </p>
      </div>

      {/* Filters */}
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-4">
          <Select value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)}>
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </Select>
          <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </Select>
          <Select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}>
            <option value="">All Priorities</option>
            {["Low", "Normal", "High", "Urgent"].map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </Select>
          <div className="flex gap-2">
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ticket # or title..."
            />
            <Button size="sm" variant="outline" onClick={loadData}>
              <Search className="h-4 w-4" />
            </Button>
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-6 lg:grid-cols-5">
        {/* Ticket List */}
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Tickets ({tickets.length})</CardTitle>
          </CardHeader>
          <CardContent className="max-h-[600px] space-y-2 overflow-y-auto">
            {tickets.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => handleSelect(t)}
                className={`w-full rounded-lg border p-3 text-left text-xs transition-colors ${
                  selected?.id === t.id ? "border-primary bg-primary/5" : "border-border hover:bg-accent/50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold">{t.ticket_number}</span>
                  <StatusBadge status={t.status} />
                </div>
                <p className="mt-1 font-medium">{t.title}</p>
                <p className="mt-1 text-muted-foreground">
                  {t.employee_name} · {t.department_name} · {t.priority}
                </p>
              </button>
            ))}
          </CardContent>
        </Card>

        {/* Ticket Detail */}
        <Card className="lg:col-span-3">
          {selected ? (
            <>
              <CardHeader>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <CardTitle>
                      {selected.ticket_number} — {selected.title}
                    </CardTitle>
                    <p className="mt-1 text-xs text-muted-foreground">
                      Requester: {selected.employee_name} ({selected.employee_code}) · {selected.department_name} ·{" "}
                      {selected.category}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={selected.priority} />
                    <StatusBadge status={selected.status} />
                  </div>
                </div>
              </CardHeader>
              <CardContent className="space-y-4 text-xs">
                <div className="rounded-lg border border-border bg-muted/40 p-3 text-sm">
                  {selected.description}
                </div>

                {canUpdate && (
                  <form onSubmit={handleUpdateTicket} className="space-y-3 rounded-lg border border-border p-3">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">Update Ticket</span>
                      {canOverride && (
                        <Button type="button" size="sm" variant="ghost" onClick={handleReclassify}>
                          <RefreshCw className="h-3.5 w-3.5" />
                          Manual Reclassify
                        </Button>
                      )}
                    </div>
                    <Select value={nextStatus} onChange={(e) => setNextStatus(e.target.value)}>
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </Select>
                    <Textarea
                      value={resNotes}
                      onChange={(e) => setResNotes(e.target.value)}
                      placeholder="Resolution notes..."
                    />
                    <div className="flex items-center justify-between">
                      <label className="inline-flex cursor-pointer items-center gap-1.5 text-primary hover:underline">
                        <Paperclip className="h-3.5 w-3.5" />
                        Attach file ({selected.attachments.length})
                        <input
                          type="file"
                          className="hidden"
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            if (f) handleUploadAttachment(f);
                          }}
                        />
                      </label>
                      <Button type="submit" size="sm">
                        Save Status Update
                      </Button>
                    </div>
                  </form>
                )}

                <div className="space-y-2">
                  <div className="font-semibold">Comments ({selected.comments.length})</div>
                  <div className="max-h-40 space-y-1.5 overflow-y-auto">
                    {selected.comments.map((c) => (
                      <div key={c.id} className="rounded-lg border border-border p-2.5">
                        <div className="flex justify-between font-medium">
                          <span>
                            {c.author_name}{" "}
                            {c.is_internal && <span className="text-amber-600">(Internal Note)</span>}
                          </span>
                          <span className="text-muted-foreground">{formatDateTime(c.created_at)}</span>
                        </div>
                        <p className="mt-1">{c.body}</p>
                      </div>
                    ))}
                  </div>
                  <form onSubmit={handleAddComment} className="space-y-2">
                    <div className="flex gap-2">
                      <Input
                        value={commentBody}
                        onChange={(e) => setCommentBody(e.target.value)}
                        placeholder="Write a comment or update..."
                      />
                      <Button type="submit" size="sm">
                        Post
                      </Button>
                    </div>
                    {canUpdate && (
                      <label className="flex items-center gap-1.5 text-muted-foreground">
                        <input
                          type="checkbox"
                          checked={isInternal}
                          onChange={(e) => setIsInternal(e.target.checked)}
                        />
                        Mark as internal staff note
                      </label>
                    )}
                  </form>
                </div>
              </CardContent>
            </>
          ) : (
            <CardContent className="p-8 text-center text-sm text-muted-foreground">
              Select a ticket to view details.
            </CardContent>
          )}
        </Card>
      </div>
    </div>
  );
}
