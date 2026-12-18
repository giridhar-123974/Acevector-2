"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  Check,
  Plus,
  Send,
  Sparkles,
  X,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { PublicLandingPage } from "@/components/home/PublicLandingPage";
import { apiRequest } from "@/services/api";
import { formatDate, formatDateTime } from "@/lib/utils";
import type {
  AnalyticsSummary,
  ClassificationPreview,
  EmployeeRequest,
  LeaveBalance,
  ProblemRadarSignal,
  TaskItem,
} from "@/types";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";

const EXAMPLE_PROMPTS = [
  "I need a new laptop for a new project",
  "I cannot access my company email",
  "I want to apply for leave next week",
  "I need reimbursement for client travel",
];

function getGreeting(): string {
  const hr = new Date().getHours();
  if (hr < 12) return "Good morning";
  if (hr < 17) return "Good afternoon";
  return "Good evening";
}

export default function HomePage() {
  const { user, loading, hasPermission } = useAuth();
  const isHrOrExec = hasPermission("hr_dashboard:read") || hasPermission("executive_dashboard:read");
  const isManager = hasPermission("manager_dashboard:read");

  const [welcomeToast, setWelcomeToast] = useState<string | null>(null);
  const [summary, setSummary] = useState<AnalyticsSummary | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [myRequests, setMyRequests] = useState<EmployeeRequest[]>([]);
  const [balances, setBalances] = useState<LeaveBalance[]>([]);
  const [unreadAlerts, setUnreadAlerts] = useState(0);
  const [radarSignals, setRadarSignals] = useState<ProblemRadarSignal[]>([]);

  // New Request box
  const [aiMessage, setAiMessage] = useState("");
  const [preview, setPreview] = useState<ClassificationPreview | null>(null);
  const [submittingReq, setSubmittingReq] = useState(false);
  const [createdReq, setCreatedReq] = useState<EmployeeRequest | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const msg = sessionStorage.getItem("peopleflow_welcome_toast");
      if (msg) {
        setWelcomeToast(msg);
        sessionStorage.removeItem("peopleflow_welcome_toast");
        const t = setTimeout(() => setWelcomeToast(null), 5000);
        return () => clearTimeout(t);
      }
    }
  }, [user]);

  const loadData = async () => {
    try {
      const [taskList, reqList, balList, unreadRes] = await Promise.all([
        apiRequest<TaskItem[]>(isHrOrExec || isManager ? "/tasks" : "/tasks?mine_only=true"),
        apiRequest<EmployeeRequest[]>("/requests?mine_only=true&limit=6"),
        apiRequest<LeaveBalance[]>("/leave/balances"),
        apiRequest<{ unread_count: number }>("/notifications/unread-count"),
      ]);
      setTasks(taskList);
      setMyRequests(reqList);
      setBalances(balList);
      setUnreadAlerts(unreadRes.unread_count);

      if (isHrOrExec || isManager) {
        const sum = await apiRequest<AnalyticsSummary>("/analytics/summary");
        setSummary(sum);
      }
      if (hasPermission("problem_radar:read")) {
        const radar = await apiRequest<{ signals: ProblemRadarSignal[] }>("/ai/problem-radar");
        setRadarSignals(radar.signals.slice(0, 3));
      }
    } catch {
      // handled per card
    }
  };

  useEffect(() => {
    if (user) loadData();
  }, [user]);

  useEffect(() => {
    const t = aiMessage.trim();
    if (t.length < 6) {
      setPreview(null);
      return;
    }
    const timer = setTimeout(() => {
      apiRequest<ClassificationPreview>("/requests/classify-preview", {
        method: "POST",
        body: JSON.stringify({ message: t }),
      })
        .then(setPreview)
        .catch(() => {});
    }, 300);
    return () => clearTimeout(timer);
  }, [aiMessage]);

  if (!loading && !user) {
    return <PublicLandingPage />;
  }

  const handleQuickRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiMessage.trim()) return;
    setSubmittingReq(true);
    try {
      const res = await apiRequest<EmployeeRequest>("/requests", {
        method: "POST",
        body: JSON.stringify({ message: aiMessage.trim() }),
      });
      setCreatedReq(res);
      setAiMessage("");
      setPreview(null);
      await loadData();
    } finally {
      setSubmittingReq(false);
    }
  };

  const handleManagerTaskDecision = async (taskId: number, approve: boolean) => {
    if (approve) {
      await apiRequest(`/tasks/${taskId}/approve`, {
        method: "POST",
        body: JSON.stringify({ comments: "Approved from dashboard" }),
      });
    } else {
      const feedback = window.prompt("Feedback / requested changes:", "Please update and resubmit.");
      if (!feedback) return;
      await apiRequest(`/tasks/${taskId}/reject`, {
        method: "POST",
        body: JSON.stringify({ comments: feedback, request_changes: true }),
      });
    }
    await loadData();
  };

  const firstName = user?.full_name.split(" ")[0] || "there";
  const annualLeft = balances.find((b) => b.leave_type === "Annual")?.available_days ?? 0;
  const awaitingReviewTasks = tasks.filter((t) => t.status === "Submitted for Review");

  return (
    <div className="space-y-6">
      {/* Greeting & KPI Strip (matching Screenshot 3) */}
      <Card className="border-border bg-card">
        <CardContent className="p-6 space-y-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-extrabold tracking-tight text-foreground sm:text-3xl">
                {getGreeting()}, {firstName}
              </h1>
              <p className="mt-1 text-sm text-muted-foreground">
                You are signed in as{" "}
                <strong className="text-foreground">{user?.role.name}</strong> ·{" "}
                {user?.employee?.department_name || "Operations"} ·{" "}
                {user?.employee?.employee_code || "PF-USER"}. Describe any problem below — PeopleFlow routes it to the right department automatically.
              </p>
            </div>
            {(isHrOrExec || isManager) && (
              <Link href="/tasks?new=1">
                <Button size="sm" className="bg-[#0F766E] text-white hover:bg-[#0D665F]">
                  <Plus className="h-4 w-4" />
                  Assign Task
                </Button>
              </Link>
            )}
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-border bg-background/60 p-4">
              <div className="text-2xl font-bold text-foreground">
                {summary ? summary.total_requests : myRequests.length}
              </div>
              <div className="mt-0.5 text-xs text-muted-foreground">
                {summary ? "Total requests" : "My requests"}
              </div>
            </div>
            <div className="rounded-xl border border-border bg-background/60 p-4">
              <div className="text-2xl font-bold text-foreground">
                {summary ? summary.pending_approvals + awaitingReviewTasks.length : tasks.length}
              </div>
              <div className="mt-0.5 text-xs text-muted-foreground">
                {summary ? "Awaiting approval" : "My assigned tasks"}
              </div>
            </div>
            <div className="rounded-xl border border-border bg-background/60 p-4">
              <div className="text-2xl font-bold text-foreground">{annualLeft} days</div>
              <div className="mt-0.5 text-xs text-muted-foreground">Annual leave left</div>
            </div>
            <div className="rounded-xl border border-border bg-background/60 p-4">
              <div className="text-2xl font-bold text-foreground">{unreadAlerts}</div>
              <div className="mt-0.5 text-xs text-muted-foreground">Unread alerts</div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* NEW REQUEST Box (matching Screenshot 3) */}
      <Card className="border-border bg-card">
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-2">
          <CardTitle className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
            NEW REQUEST
          </CardTitle>
          <span className="text-xs text-muted-foreground">
            Classification is checked by company rules · approvals stay human
          </span>
        </CardHeader>
        <CardContent className="space-y-3">
          <form onSubmit={handleQuickRequest} className="space-y-3">
            <Textarea
              value={aiMessage}
              onChange={(e) => setAiMessage(e.target.value)}
              placeholder="Describe what you need — e.g. I need a new laptop for a new project"
              className="min-h-[82px] border-border bg-background text-sm focus-visible:ring-[#0F766E]"
            />

            {preview && (
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-teal-200 bg-teal-50/70 px-3 py-2 text-xs text-teal-900 dark:border-teal-900 dark:bg-teal-950/30 dark:text-teal-200">
                <div className="flex flex-wrap items-center gap-2">
                  <Sparkles className="h-3.5 w-3.5 text-[#0F766E]" />
                  <span>
                    Routed to <strong>{preview.department}</strong> · {preview.category} · Priority:{" "}
                    <strong>{preview.priority}</strong>
                  </span>
                </div>
                <span>Confidence: {Math.round(preview.confidence * 100)}%</span>
              </div>
            )}

            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                <span>Try an example:</span>
                {EXAMPLE_PROMPTS.map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    onClick={() => setAiMessage(ex)}
                    className="rounded-full border border-border bg-muted/50 px-2.5 py-1 text-[11px] hover:border-[#0F766E] hover:text-foreground"
                  >
                    {ex}
                  </button>
                ))}
              </div>
              <Button
                type="submit"
                disabled={submittingReq || aiMessage.trim().length < 4}
                className="bg-[#0F766E] text-white hover:bg-[#0D665F]"
              >
                <Send className="h-4 w-4" />
                {submittingReq ? "Submitting..." : "Submit request"}
              </Button>
            </div>
          </form>

          {createdReq && (
            <div className="flex items-center justify-between rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-800">
              <span>
                Created <strong>{createdReq.ticket?.ticket_number}</strong> → Routed to{" "}
                <strong>{createdReq.department_name}</strong> ({createdReq.status})
              </span>
              <Link href="/requests" className="font-semibold underline">
                View request
              </Link>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Role-Specific Operational Sections */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* Tasks Panel (Employee My Tasks or Manager Review Queue) */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <CardTitle>
              {isManager && awaitingReviewTasks.length > 0
                ? `Tasks Awaiting Review (${awaitingReviewTasks.length})`
                : `Work Tasks (${tasks.length})`}
            </CardTitle>
            <Link href="/tasks" className="text-xs font-semibold text-[#0F766E] hover:underline">
              Open Tasks <ArrowRight className="inline h-3 w-3" />
            </Link>
          </CardHeader>
          <CardContent className="space-y-2.5 text-xs">
            {(isManager && awaitingReviewTasks.length > 0 ? awaitingReviewTasks : tasks.slice(0, 4)).map((t) => (
              <div key={t.id} className="rounded-xl border border-border p-3 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <Link href={`/tasks/${t.id}`} className="font-semibold text-sm hover:text-[#0F766E] hover:underline">
                    {t.title}
                  </Link>
                  <StatusBadge status={t.status} />
                </div>
                <div className="flex items-center justify-between text-muted-foreground">
                  <span>{t.task_number} · {t.assigned_to_name} · Due {formatDate(t.due_date)}</span>
                  <span className="font-semibold text-foreground">{t.progress_percent}%</span>
                </div>
                {isManager && t.status === "Submitted for Review" && (
                  <div className="flex gap-2 pt-1">
                    <Button size="sm" className="bg-[#0F766E] text-white" onClick={() => handleManagerTaskDecision(t.id, true)}>
                      <Check className="h-3.5 w-3.5" /> Approve
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => handleManagerTaskDecision(t.id, false)}>
                      <X className="h-3.5 w-3.5" /> Request Changes
                    </Button>
                  </div>
                )}
              </div>
            ))}
          </CardContent>
        </Card>

        {/* ProblemRadar (for Managers/HR/Exec) OR Recent Requests (for Employees) */}
        {radarSignals.length > 0 ? (
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle className="flex items-center gap-2">
                <Activity className="h-4 w-4 text-rose-600" />
                ProblemRadar Signals ({radarSignals.length})
              </CardTitle>
              <Link href="/problem-radar" className="text-xs font-semibold text-[#0F766E] hover:underline">
                Inspect all <ArrowRight className="inline h-3 w-3" />
              </Link>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {radarSignals.map((sig) => (
                <div key={sig.id} className="rounded-xl border border-border p-3 space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-sm">{sig.title}</span>
                    <StatusBadge status={sig.severity} />
                  </div>
                  <p className="text-muted-foreground">{sig.department} · {sig.summary}</p>
                </div>
              ))}
            </CardContent>
          </Card>
        ) : (
          <Card>
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>Recent Requests</CardTitle>
              <Link href="/requests" className="text-xs font-semibold text-[#0F766E] hover:underline">
                View all <ArrowRight className="inline h-3 w-3" />
              </Link>
            </CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {myRequests.slice(0, 4).map((r) => (
                <div key={r.id} className="flex items-center justify-between rounded-xl border border-border p-3">
                  <div className="min-w-0 pr-2">
                    <div className="truncate font-semibold">{r.title}</div>
                    <div className="text-muted-foreground">
                      {r.ticket?.ticket_number} · {r.department_name} · {formatDateTime(r.created_at)}
                    </div>
                  </div>
                  <StatusBadge status={r.status} />
                </div>
              ))}
            </CardContent>
          </Card>
        )}
      </div>

      {/* Welcome Toast (matching Screenshot 3) */}
      {welcomeToast && (
        <div className="fixed bottom-6 left-1/2 z-50 -translate-x-1/2 rounded-xl bg-[#0F2038] px-5 py-3 text-xs font-semibold text-white shadow-xl">
          {welcomeToast}
        </div>
      )}
    </div>
  );
}
