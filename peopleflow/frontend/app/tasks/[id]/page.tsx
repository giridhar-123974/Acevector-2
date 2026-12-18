"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Check, Paperclip, Send, X } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDate, formatDateTime } from "@/lib/utils";
import type { TaskItem } from "@/types";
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

export default function TaskDetailPage() {
  const params = useParams<{ id: string }>();
  const taskId = Number(params.id);
  const { user, hasPermission } = useAuth();

  const [task, setTask] = useState<TaskItem | null>(null);
  const [progress, setProgress] = useState(0);
  const [nextStatus, setNextStatus] = useState("In Progress");
  const [notes, setNotes] = useState("");
  const [blockerReason, setBlockerReason] = useState("");
  const [commentBody, setCommentBody] = useState("");
  const [error, setError] = useState<string | null>(null);

  const loadTask = async () => {
    const data = await apiRequest<TaskItem>(`/tasks/${taskId}`);
    setTask(data);
    setProgress(data.progress_percent);
    setNextStatus(data.status);
    setBlockerReason(data.blocker_reason || "");
  };

  useEffect(() => {
    if (taskId) loadTask();
  }, [taskId]);

  if (!task) {
    return <div className="text-sm text-muted-foreground">Loading task details...</div>;
  }

  const isAssignee = user?.employee?.id === task.assigned_to_employee_id;
  const canReview =
    (hasPermission("tasks:approve") || hasPermission("tasks:review")) && !isAssignee;

  const handleProgressUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest(`/tasks/${task.id}/updates`, {
        method: "POST",
        body: JSON.stringify({
          status: nextStatus,
          progress_percent: Number(progress),
          notes: notes || undefined,
          blocker_reason: nextStatus === "Blocked" ? blockerReason : undefined,
        }),
      });
      setNotes("");
      await loadTask();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update task");
    }
  };

  const handleSubmitForReview = async () => {
    setError(null);
    try {
      await apiRequest(`/tasks/${task.id}/submit`, {
        method: "POST",
        body: JSON.stringify({ notes: notes || "Submitted for manager review." }),
      });
      setNotes("");
      await loadTask();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit task");
    }
  };

  const handleReviewDecision = async (approve: boolean) => {
    const comments = window.prompt(
      approve ? "Approval comment:" : "Feedback / requested changes (required):",
      approve ? "Approved." : ""
    );
    if (!approve && !comments) return;
    await apiRequest(`/tasks/${task.id}/${approve ? "approve" : "reject"}`, {
      method: "POST",
      body: JSON.stringify({
        comments: comments || undefined,
        request_changes: !approve,
      }),
    });
    await loadTask();
  };

  const handleAddComment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!commentBody.trim()) return;
    await apiRequest(`/tasks/${task.id}/comments`, {
      method: "POST",
      body: JSON.stringify({ body: commentBody.trim() }),
    });
    setCommentBody("");
    await loadTask();
  };

  const handleUpload = async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    await apiRequest(`/tasks/${task.id}/attachments`, { method: "POST", body: form });
    await loadTask();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link href="/tasks">
            <Button variant="outline" size="sm">
              <ArrowLeft className="h-4 w-4" />
              Back to Tasks
            </Button>
          </Link>
          <div>
            <h1 className="text-xl font-bold tracking-tight">
              {task.task_number} — {task.title}
            </h1>
            <p className="text-xs text-muted-foreground">
              {task.department_name} · Assigned to {task.assigned_to_name} by {task.assigned_by_name}
            </p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={task.priority} />
          <StatusBadge status={task.status} />
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          {error}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        {/* Main Details & Updates */}
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle>Task Instructions & Progress ({task.progress_percent}%)</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4 text-sm">
              <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                <div className="h-full bg-primary transition-all" style={{ width: `${task.progress_percent}%` }} />
              </div>
              <p>{task.description}</p>
              {task.instructions && (
                <div className="rounded-lg border border-border bg-muted/40 p-3 text-xs">
                  <div className="font-semibold">Instructions</div>
                  <p className="mt-1">{task.instructions}</p>
                </div>
              )}
              {task.blocker_reason && (
                <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-800">
                  <strong>Active Blocker:</strong> {task.blocker_reason}
                </div>
              )}
              <div className="grid grid-cols-2 gap-3 text-xs text-muted-foreground sm:grid-cols-4">
                <div><strong>Start:</strong> {formatDate(task.start_date)}</div>
                <div><strong>Due:</strong> {formatDate(task.due_date)}</div>
                <div><strong>Project:</strong> {task.related_project || "General"}</div>
                <div><strong>Review Required:</strong> {task.approval_required ? "Yes" : "No"}</div>
              </div>
            </CardContent>
          </Card>

          {/* Employee Progress Update / Submit */}
          {(isAssignee || hasPermission("tasks:assign")) && task.status !== "Completed" && (
            <Card>
              <CardHeader>
                <CardTitle>Update Progress / Report Blocker</CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handleProgressUpdate} className="space-y-3 text-xs">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="font-medium">Status</label>
                      <Select value={nextStatus} onChange={(e) => setNextStatus(e.target.value)}>
                        <option value="Not Started">Not Started</option>
                        <option value="In Progress">In Progress</option>
                        <option value="Blocked">Blocked</option>
                        {!task.approval_required && <option value="Completed">Completed</option>}
                      </Select>
                    </div>
                    <div>
                      <label className="font-medium">Progress ({progress}%)</label>
                      <Input
                        type="range"
                        min={0}
                        max={100}
                        value={progress}
                        onChange={(e) => setProgress(Number(e.target.value))}
                      />
                    </div>
                  </div>
                  {nextStatus === "Blocked" && (
                    <Input
                      required
                      value={blockerReason}
                      onChange={(e) => setBlockerReason(e.target.value)}
                      placeholder="Describe what is blocking this task..."
                    />
                  )}
                  <Textarea
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    placeholder="Progress notes..."
                  />
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="inline-flex cursor-pointer items-center gap-1.5 text-primary hover:underline">
                      <Paperclip className="h-3.5 w-3.5" />
                      Upload Evidence ({task.attachments.length})
                      <input
                        type="file"
                        className="hidden"
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (f) handleUpload(f);
                        }}
                      />
                    </label>
                    <div className="flex gap-2">
                      <Button type="submit" variant="outline" size="sm">
                        Save Progress
                      </Button>
                      {isAssignee && (
                        <Button type="button" size="sm" onClick={handleSubmitForReview}>
                          <Send className="h-3.5 w-3.5" />
                          {task.approval_required ? "Submit for Review" : "Mark Completed"}
                        </Button>
                      )}
                    </div>
                  </div>
                </form>
              </CardContent>
            </Card>
          )}

          {/* Manager Review Panel */}
          {canReview && task.status === "Submitted for Review" && (
            <Card className="border-amber-300">
              <CardHeader>
                <CardTitle>Manager Review Decision</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-wrap items-center justify-between gap-3 text-xs">
                <span>Work was submitted on {formatDateTime(task.submitted_at)}. Review evidence and decide:</span>
                <div className="flex gap-2">
                  <Button size="sm" onClick={() => handleReviewDecision(true)}>
                    <Check className="h-3.5 w-3.5" />
                    Approve Work
                  </Button>
                  <Button size="sm" variant="danger" onClick={() => handleReviewDecision(false)}>
                    <X className="h-3.5 w-3.5" />
                    Request Changes
                  </Button>
                </div>
              </CardContent>
            </Card>
          )}

          {/* Comments */}
          <Card>
            <CardHeader>
              <CardTitle>Discussion & Comments ({task.comments.length})</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {task.comments.map((c) => (
                <div key={c.id} className="rounded-lg border border-border p-3">
                  <div className="flex justify-between font-semibold">
                    <span>{c.author_name}</span>
                    <span className="text-muted-foreground">{formatDateTime(c.created_at)}</span>
                  </div>
                  <p className="mt-1">{c.body}</p>
                </div>
              ))}
              <form onSubmit={handleAddComment} className="flex gap-2">
                <Input
                  value={commentBody}
                  onChange={(e) => setCommentBody(e.target.value)}
                  placeholder="Write a comment..."
                />
                <Button type="submit" size="sm">Post</Button>
              </form>
            </CardContent>
          </Card>
        </div>

        {/* Right Rail: Timeline & Approval History */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Activity Timeline</CardTitle>
            </CardHeader>
            <CardContent className="max-h-96 space-y-3 overflow-y-auto text-xs">
              {task.updates.map((u) => (
                <div key={u.id} className="border-l-2 border-primary/40 pl-3 space-y-0.5">
                  <div className="font-semibold">
                    {u.new_status} ({u.progress_percent}%)
                  </div>
                  <div className="text-muted-foreground">
                    {u.updated_by_name} · {formatDateTime(u.created_at)}
                  </div>
                  {u.notes && <p>{u.notes}</p>}
                  {u.blocker_reason && <p className="text-red-600">Blocker: {u.blocker_reason}</p>}
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Approval History</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs">
              {task.approvals.length === 0 ? (
                <p className="text-muted-foreground">No review decisions recorded yet.</p>
              ) : (
                task.approvals.map((a) => (
                  <div key={a.id} className="rounded-lg border border-border p-2.5">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold">{a.reviewer_name}</span>
                      <StatusBadge status={a.decision} />
                    </div>
                    {a.comments && <p className="mt-1 text-muted-foreground">{a.comments}</p>}
                    <div className="mt-1 text-[11px] text-muted-foreground">{formatDateTime(a.decided_at)}</div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
