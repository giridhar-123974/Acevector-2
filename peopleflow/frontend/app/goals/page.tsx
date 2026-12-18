"use client";

import React, { useEffect, useState } from "react";
import { MessageSquarePlus, Plus, Target } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDate, formatDateTime } from "@/lib/utils";
import type { EmployeeDetail, EmployeeGoalItem } from "@/types";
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

interface FeedbackItem {
  id: number;
  employee_name?: string;
  author_name?: string;
  feedback_type: string;
  comment: string;
  created_at: string;
}

export default function GoalsPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("goals:manage");

  const [goals, setGoals] = useState<EmployeeGoalItem[]>([]);
  const [feedback, setFeedback] = useState<FeedbackItem[]>([]);
  const [employees, setEmployees] = useState<EmployeeDetail[]>([]);

  // New goal form
  const [showAddGoal, setShowAddGoal] = useState(false);
  const [targetEmpId, setTargetEmpId] = useState("");
  const [gTitle, setGTitle] = useState("");
  const [gDesc, setGDesc] = useState("");
  const [gCat, setGCat] = useState("Feature Delivery");
  const [gTraining, setGTraining] = useState("");

  // Feedback form
  const [fbEmpId, setFbEmpId] = useState("");
  const [fbType, setFbType] = useState("Praise");
  const [fbComment, setFbComment] = useState("");

  const loadData = async () => {
    const [gList, fList] = await Promise.all([
      apiRequest<EmployeeGoalItem[]>("/goals"),
      apiRequest<FeedbackItem[]>("/goals/feedback/all"),
    ]);
    setGoals(gList);
    setFeedback(fList);

    if (canManage) {
      const eList = await apiRequest<EmployeeDetail[]>("/employees");
      setEmployees(eList);
      if (!targetEmpId && eList.length > 0) {
        setTargetEmpId(String(eList[0].id));
        setFbEmpId(String(eList[0].id));
      }
    }
  };

  useEffect(() => {
    loadData();
  }, [canManage]);

  const handleCreateGoal = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/goals", {
      method: "POST",
      body: JSON.stringify({
        employee_id: Number(targetEmpId),
        title: gTitle,
        description: gDesc,
        category: gCat,
        training_module: gTraining || undefined,
      }),
    });
    setGTitle("");
    setGDesc("");
    setGTraining("");
    setShowAddGoal(false);
    await loadData();
  };

  const handleUpdateProgress = async (goal: EmployeeGoalItem) => {
    const pct = window.prompt("Update goal progress % (0-100):", String(goal.progress_percent));
    if (pct === null) return;
    const assessment = window.prompt("Self-assessment note:", goal.self_assessment || "");
    await apiRequest(`/goals/${goal.id}`, {
      method: "PATCH",
      body: JSON.stringify({
        progress_percent: Math.max(0, Math.min(100, Number(pct) || 0)),
        self_assessment: assessment ?? undefined,
      }),
    });
    await loadData();
  };

  const handlePostFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/goals/feedback", {
      method: "POST",
      body: JSON.stringify({
        employee_id: Number(fbEmpId),
        feedback_type: fbType,
        comment: fbComment,
      }),
    });
    setFbComment("");
    await loadData();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Performance, Goals & Development</h1>
          <p className="text-sm text-muted-foreground">
            Role-aligned goals, developmental feedback, and training milestones (human-reviewed, never automated employment decisions).
          </p>
        </div>
        {canManage && (
          <Button onClick={() => setShowAddGoal(!showAddGoal)}>
            <Plus className="h-4 w-4" />
            Assign Goal
          </Button>
        )}
      </div>

      {canManage && showAddGoal && (
        <Card>
          <CardHeader><CardTitle>Assign Role-Specific Goal</CardTitle></CardHeader>
          <CardContent>
            <form onSubmit={handleCreateGoal} className="grid gap-3 text-sm sm:grid-cols-2">
              <Select value={targetEmpId} onChange={(e) => setTargetEmpId(e.target.value)}>
                {employees.map((e) => (
                  <option key={e.id} value={e.id}>{e.full_name} ({e.designation})</option>
                ))}
              </Select>
              <Input value={gCat} onChange={(e) => setGCat(e.target.value)} placeholder="Category (e.g. Code Quality, SLA Adherence)" />
              <Input required className="sm:col-span-2" value={gTitle} onChange={(e) => setGTitle(e.target.value)} placeholder="Goal Title" />
              <Textarea required className="sm:col-span-2" value={gDesc} onChange={(e) => setGDesc(e.target.value)} placeholder="Goal description & quality criteria" />
              <Input className="sm:col-span-2" value={gTraining} onChange={(e) => setGTraining(e.target.value)} placeholder="Linked Training Module (optional)" />
              <div className="sm:col-span-2 flex justify-end"><Button type="submit">Save Goal</Button></div>
            </form>
          </CardContent>
        </Card>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          {goals.map((g) => (
            <Card key={g.id}>
              <CardHeader className="pb-2">
                <div className="flex items-center justify-between gap-2">
                  <CardTitle className="flex items-center gap-2 text-base">
                    <Target className="h-4 w-4 text-primary" />
                    {g.title}
                  </CardTitle>
                  <StatusBadge status={g.status} />
                </div>
                <p className="text-xs text-muted-foreground">
                  {g.employee_name} · {g.category} · Due {formatDate(g.due_date)}
                </p>
              </CardHeader>
              <CardContent className="space-y-3 text-xs">
                <p className="text-sm">{g.description}</p>
                <div>
                  <div className="flex justify-between font-medium mb-1">
                    <span>Goal Progress</span>
                    <span>{g.progress_percent}%</span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-muted">
                    <div className="h-full bg-primary" style={{ width: `${g.progress_percent}%` }} />
                  </div>
                </div>
                {g.training_module && (
                  <div className="rounded-lg border border-border bg-muted/40 p-2.5">
                    Training: <strong>{g.training_module}</strong> ({g.training_progress_percent}%)
                  </div>
                )}
                {g.self_assessment && (
                  <div className="text-muted-foreground">
                    <strong>Self-Assessment:</strong> {g.self_assessment}
                  </div>
                )}
                <Button size="sm" variant="outline" onClick={() => handleUpdateProgress(g)}>
                  Update Progress & Self-Assessment
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>

        <div className="space-y-4">
          {canManage && (
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-sm">
                  <MessageSquarePlus className="h-4 w-4 text-primary" />
                  Share Manager Feedback
                </CardTitle>
              </CardHeader>
              <CardContent>
                <form onSubmit={handlePostFeedback} className="space-y-2.5 text-xs">
                  <Select value={fbEmpId} onChange={(e) => setFbEmpId(e.target.value)}>
                    {employees.map((e) => (
                      <option key={e.id} value={e.id}>{e.full_name}</option>
                    ))}
                  </Select>
                  <Select value={fbType} onChange={(e) => setFbType(e.target.value)}>
                    <option value="Praise">Praise</option>
                    <option value="Coaching">Coaching</option>
                    <option value="Development">Development</option>
                  </Select>
                  <Textarea required value={fbComment} onChange={(e) => setFbComment(e.target.value)} placeholder="Constructive feedback..." />
                  <Button type="submit" size="sm" className="w-full">Send Feedback</Button>
                </form>
              </CardContent>
            </Card>
          )}

          <Card>
            <CardHeader><CardTitle className="text-sm">Recent Feedback</CardTitle></CardHeader>
            <CardContent className="space-y-2.5 text-xs">
              {feedback.map((f) => (
                <div key={f.id} className="rounded-lg border border-border p-3 space-y-1">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">{f.employee_name}</span>
                    <StatusBadge status={f.feedback_type} />
                  </div>
                  <p>{f.comment}</p>
                  <div className="text-[11px] text-muted-foreground">
                    From {f.author_name} · {formatDateTime(f.created_at)}
                  </div>
                </div>
              ))}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
