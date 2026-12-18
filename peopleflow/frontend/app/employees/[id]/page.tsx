"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, UserCircle } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDate, formatDateTime } from "@/lib/utils";
import type { EmployeeDetail } from "@/types";
import { Button, Card, CardContent, CardHeader, CardTitle, StatusBadge } from "@/components/ui/primitives";

type TabKey = "overview" | "tasks" | "requests" | "goals" | "training" | "feedback" | "activity";

interface ActivityBundle {
  tasks: { id: number; task_number: string; title: string; priority: string; status: string; progress_percent: number; due_date?: string }[];
  requests: { id: number; request_number: string; title: string; department_name?: string; status: string; created_at: string }[];
  goals: { id: number; title: string; category: string; progress_percent: number; status: string; due_date?: string; training_module?: string; training_progress_percent: number }[];
  feedback: { id: number; author_name?: string; feedback_type: string; comment: string; created_at: string }[];
  activity_history: { id: number; action: string; summary: string; created_at: string }[];
}

export default function EmployeeProfileDetailPage() {
  const params = useParams<{ id: string }>();
  const empId = Number(params.id);
  const { hasPermission } = useAuth();
  const canManage = hasPermission("employees:manage");

  const [emp, setEmp] = useState<EmployeeDetail | null>(null);
  const [bundle, setBundle] = useState<ActivityBundle | null>(null);
  const [bundleForbidden, setBundleForbidden] = useState(false);
  const [tab, setTab] = useState<TabKey>("overview");

  const load = async () => {
    const profile = await apiRequest<EmployeeDetail>(`/employees/${empId}`);
    setEmp(profile);
    try {
      const act = await apiRequest<ActivityBundle>(`/employees/${empId}/activity`);
      setBundle(act);
      setBundleForbidden(false);
    } catch {
      setBundleForbidden(true);
    }
  };

  useEffect(() => {
    if (empId) load();
  }, [empId]);

  const handleDeactivateToggle = async () => {
    if (!emp) return;
    const next = emp.employment_status === "active" ? "inactive" : "active";
    if (!window.confirm(`Set ${emp.full_name} employment status to ${next}?`)) return;
    await apiRequest(`/employees/${emp.id}`, {
      method: "PATCH",
      body: JSON.stringify({ employment_status: next }),
    });
    await load();
  };

  if (!emp) return <div className="text-sm text-muted-foreground">Loading employee profile...</div>;

  const tabs: { key: TabKey; label: string }[] = [
    { key: "overview", label: "Overview" },
    { key: "tasks", label: "Tasks" },
    { key: "requests", label: "Requests" },
    { key: "goals", label: "Goals" },
    { key: "training", label: "Training" },
    { key: "feedback", label: "Feedback" },
    { key: "activity", label: "Activity History" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link href="/employees">
            <Button variant="outline" size="sm">
              <ArrowLeft className="h-4 w-4" />
              Directory
            </Button>
          </Link>
          <div className="flex items-center gap-3">
            <UserCircle className="h-10 w-10 text-primary" />
            <div>
              <h1 className="text-xl font-bold">{emp.full_name}</h1>
              <p className="text-xs text-muted-foreground">
                {emp.employee_code} · {emp.designation} · {emp.department_name}
              </p>
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <StatusBadge status={emp.employment_status} />
          {canManage && (
            <Button size="sm" variant="outline" onClick={handleDeactivateToggle}>
              {emp.employment_status === "active" ? "Deactivate" : "Reactivate"}
            </Button>
          )}
        </div>
      </div>

      {/* Tabs */}
      <div className="flex flex-wrap gap-1.5 border-b border-border pb-2">
        {tabs.map((t) => (
          <Button
            key={t.key}
            size="sm"
            variant={tab === t.key ? "primary" : "ghost"}
            onClick={() => setTab(t.key)}
          >
            {t.label}
          </Button>
        ))}
      </div>

      {tab === "overview" && (
        <Card>
          <CardHeader><CardTitle>Employee Overview</CardTitle></CardHeader>
          <CardContent className="grid gap-4 text-xs sm:grid-cols-2 lg:grid-cols-3">
            <div><span className="text-muted-foreground">Email</span><p className="font-semibold">{emp.email}</p></div>
            <div><span className="text-muted-foreground">Department / Team</span><p className="font-semibold">{emp.department_name} {emp.team_name ? `(${emp.team_name})` : ""}</p></div>
            <div><span className="text-muted-foreground">Reporting Manager</span><p className="font-semibold">{emp.manager_name || "Executive Leadership"}</p></div>
            <div><span className="text-muted-foreground">Joining Date</span><p className="font-semibold">{formatDate(emp.joining_date)}</p></div>
            <div><span className="text-muted-foreground">Location</span><p className="font-semibold">{emp.location}</p></div>
            <div><span className="text-muted-foreground">Role</span><p className="font-semibold">{emp.role_name || "Employee"}</p></div>
            <div className="sm:col-span-2 lg:col-span-3">
              <span className="text-muted-foreground">Skills</span>
              <div className="mt-1 flex flex-wrap gap-1.5">
                {(emp.skills && emp.skills.length > 0 ? emp.skills : ["Generalist"]).map((s) => (
                  <span key={s} className="rounded-full bg-muted px-2.5 py-0.5 font-medium">{s}</span>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {tab !== "overview" && bundleForbidden && (
        <Card>
          <CardContent className="p-6 text-xs text-muted-foreground">
            Detailed employee tasks, requests, goals, and activity records are restricted to the employee, their reporting manager, and authorized HR staff.
          </CardContent>
        </Card>
      )}

      {tab === "tasks" && bundle && (
        <Card>
          <CardHeader><CardTitle>Assigned Tasks ({bundle.tasks.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {bundle.tasks.map((t) => (
              <Link key={t.id} href={`/tasks/${t.id}`} className="flex items-center justify-between rounded-lg border border-border p-3 hover:bg-muted/40">
                <div>
                  <div className="font-semibold">{t.task_number}: {t.title}</div>
                  <div className="text-muted-foreground">{t.priority} · Progress {t.progress_percent}% · Due {formatDate(t.due_date)}</div>
                </div>
                <StatusBadge status={t.status} />
              </Link>
            ))}
          </CardContent>
        </Card>
      )}

      {tab === "requests" && bundle && (
        <Card>
          <CardHeader><CardTitle>Submitted Requests ({bundle.requests.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {bundle.requests.map((r) => (
              <div key={r.id} className="flex items-center justify-between rounded-lg border border-border p-3">
                <div>
                  <div className="font-semibold">{r.request_number}: {r.title}</div>
                  <div className="text-muted-foreground">{r.department_name} · {formatDateTime(r.created_at)}</div>
                </div>
                <StatusBadge status={r.status} />
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {tab === "goals" && bundle && (
        <Card>
          <CardHeader><CardTitle>Goals ({bundle.goals.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {bundle.goals.map((g) => (
              <div key={g.id} className="rounded-lg border border-border p-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{g.title}</span>
                  <StatusBadge status={g.status} />
                </div>
                <div className="mt-1 text-muted-foreground">{g.category} · Progress: {g.progress_percent}% · Due {formatDate(g.due_date)}</div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {tab === "training" && bundle && (
        <Card>
          <CardHeader><CardTitle>Training Modules</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {bundle.goals.filter((g) => g.training_module).map((g) => (
              <div key={g.id} className="rounded-lg border border-border p-3">
                <div className="flex justify-between font-semibold">
                  <span>{g.training_module}</span>
                  <span>{g.training_progress_percent}%</span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {tab === "feedback" && bundle && (
        <Card>
          <CardHeader><CardTitle>Feedback ({bundle.feedback.length})</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {bundle.feedback.map((f) => (
              <div key={f.id} className="rounded-lg border border-border p-3">
                <div className="flex justify-between font-semibold">
                  <span>{f.author_name} ({f.feedback_type})</span>
                  <span className="text-muted-foreground">{formatDateTime(f.created_at)}</span>
                </div>
                <p className="mt-1">{f.comment}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {tab === "activity" && bundle && (
        <Card>
          <CardHeader><CardTitle>Activity History</CardTitle></CardHeader>
          <CardContent className="space-y-2 text-xs">
            {bundle.activity_history.map((a) => (
              <div key={a.id} className="flex justify-between rounded-lg border border-border p-2.5">
                <span><strong className="font-mono text-primary">{a.action}</strong> — {a.summary}</span>
                <span className="text-muted-foreground">{formatDateTime(a.created_at)}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
