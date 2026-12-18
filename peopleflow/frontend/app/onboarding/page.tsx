"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, UserPlus } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDate } from "@/lib/utils";
import type { Department, OnboardingRecord } from "@/types";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Select,
  StatusBadge,
} from "@/components/ui/primitives";

export default function OnboardingPage() {
  const { hasPermission } = useAuth();
  const canCreateEmp = hasPermission("employees:manage");
  const canUpdateTasks = hasPermission("onboarding:update_tasks");

  const [records, setRecords] = useState<OnboardingRecord[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [showNewHire, setShowNewHire] = useState(false);

  // New employee form
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [designation, setDesignation] = useState("");
  const [deptId, setDeptId] = useState("");
  const [joiningDate, setJoiningDate] = useState("2026-12-28");
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    const [recs, depts] = await Promise.all([
      apiRequest<OnboardingRecord[]>("/onboarding"),
      apiRequest<Department[]>("/departments"),
    ]);
    setRecords(recs);
    setDepartments(depts);
    if (!deptId && depts.length > 0) setDeptId(String(depts[0].id));
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreateEmployee = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/employees", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          email,
          designation,
          department_id: Number(deptId),
          joining_date: joiningDate,
          role_code: "employee",
          trigger_onboarding: true,
        }),
      });
      setFullName("");
      setEmail("");
      setDesignation("");
      setShowNewHire(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create employee");
    }
  };

  const handleToggleTask = async (taskId: number, currentStatus: string) => {
    const nextStatus = currentStatus === "Completed" ? "Pending" : "Completed";
    try {
      await apiRequest(`/onboarding/tasks/${taskId}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      });
      await loadData();
    } catch (err) {
      alert(err instanceof Error ? err.message : "Unable to update task");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Employee Onboarding Automation</h1>
          <p className="text-sm text-muted-foreground">
            Automated Pre-Onboarding, Day 1, and Day 2+ multi-department checklists.
          </p>
        </div>
        {canCreateEmp && (
          <Button onClick={() => setShowNewHire(!showNewHire)}>
            <UserPlus className="h-4 w-4" />
            {showNewHire ? "Close Form" : "Add New Hire & Trigger Onboarding"}
          </Button>
        )}
      </div>

      {canCreateEmp && showNewHire && (
        <Card>
          <CardHeader>
            <CardTitle>Create New Employee & Generate Onboarding Plan</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreateEmployee} className="grid gap-3 text-sm sm:grid-cols-2">
              {error && (
                <div className="sm:col-span-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {error}
                </div>
              )}
              <Input required placeholder="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
              <Input required type="email" placeholder="Work Email" value={email} onChange={(e) => setEmail(e.target.value)} />
              <Input required placeholder="Designation" value={designation} onChange={(e) => setDesignation(e.target.value)} />
              <Select value={deptId} onChange={(e) => setDeptId(e.target.value)}>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </Select>
              <Input required type="date" value={joiningDate} onChange={(e) => setJoiningDate(e.target.value)} />
              <Button type="submit">Create Employee & Start Onboarding</Button>
            </form>
          </CardContent>
        </Card>
      )}

      <div className="space-y-6">
        {records.map((rec) => (
          <Card key={rec.id}>
            <CardHeader>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <CardTitle>
                    {rec.employee_name} ({rec.employee_code}) — {rec.designation}
                  </CardTitle>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {rec.department_name} · Joining {formatDate(rec.joining_date)} · Offer {rec.offer_reference}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <div className="text-right text-xs">
                    <div className="font-bold text-primary">{rec.progress_percent}%</div>
                    <div className="text-muted-foreground">
                      {rec.completed_tasks}/{rec.total_tasks} tasks
                    </div>
                  </div>
                  <StatusBadge status={rec.status} />
                </div>
              </div>
              <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-muted">
                <div
                  className="h-full bg-primary transition-all"
                  style={{ width: `${rec.progress_percent}%` }}
                />
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {["Pre-Onboarding", "Day 1", "Day 2+"].map((phase) => {
                const phaseTasks = rec.tasks.filter((t) => t.phase === phase);
                if (phaseTasks.length === 0) return null;
                return (
                  <div key={phase} className="space-y-2">
                    <div className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                      {phase}
                    </div>
                    <div className="grid gap-2 md:grid-cols-2">
                      {phaseTasks.map((t) => (
                        <div
                          key={t.id}
                          className="flex items-start justify-between gap-2 rounded-lg border border-border p-3 text-xs"
                        >
                          <div>
                            <div className="font-semibold">{t.title}</div>
                            <div className="mt-0.5 text-muted-foreground">
                              Owner: {t.owner_department} · Due {formatDate(t.due_date)}
                              {t.provisioning_requires_approval ? " · Approval-gated provisioning" : ""}
                            </div>
                          </div>
                          <div className="flex items-center gap-2 shrink-0">
                            <StatusBadge status={t.status} />
                            {canUpdateTasks && (
                              <Button
                                size="sm"
                                variant="ghost"
                                onClick={() => handleToggleTask(t.id, t.status)}
                                title="Toggle task completion"
                              >
                                <CheckCircle2 className="h-4 w-4 text-primary" />
                              </Button>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                );
              })}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
