"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, Search } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDate } from "@/lib/utils";
import type { Department, EmployeeDetail, TaskItem } from "@/types";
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

const TASK_STATUSES = [
  "Not Started",
  "In Progress",
  "Blocked",
  "Submitted for Review",
  "Changes Requested",
  "Completed",
  "Cancelled",
];

export default function TasksPage() {
  const { hasPermission } = useAuth();
  const canCreate = hasPermission("tasks:create");

  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [employees, setEmployees] = useState<EmployeeDetail[]>([]);

  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [deptFilter, setDeptFilter] = useState("");
  const [search, setSearch] = useState("");
  const [showCreate, setShowCreate] = useState(false);

  // Create form
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [instructions, setInstructions] = useState("");
  const [deptId, setDeptId] = useState("");
  const [assigneeId, setAssigneeId] = useState("");
  const [priority, setPriority] = useState("Medium");
  const [dueDate, setDueDate] = useState("2026-12-30");
  const [project, setProject] = useState("");
  const [approvalRequired, setApprovalRequired] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = async () => {
    const params = new URLSearchParams();
    if (statusFilter) params.set("status", statusFilter);
    if (priorityFilter) params.set("priority", priorityFilter);
    if (deptFilter) params.set("department_id", deptFilter);
    if (search.trim()) params.set("search", search.trim());

    const [tList, dList, eList] = await Promise.all([
      apiRequest<TaskItem[]>(`/tasks?${params.toString()}`),
      apiRequest<Department[]>("/departments"),
      apiRequest<EmployeeDetail[]>("/employees"),
    ]);
    setTasks(tList);
    setDepartments(dList);
    setEmployees(eList);
    if (!deptId && dList.length > 0) setDeptId(String(dList[0].id));
    if (!assigneeId && eList.length > 0) setAssigneeId(String(eList[0].id));
  };

  useEffect(() => {
    if (typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      if (sp.get("new") === "1") setShowCreate(true);
      if (sp.get("search")) setSearch(sp.get("search") || "");
    }
    loadData();
  }, [statusFilter, priorityFilter, deptFilter]);

  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/tasks", {
        method: "POST",
        body: JSON.stringify({
          title,
          description,
          instructions: instructions || undefined,
          department_id: Number(deptId),
          assigned_to_employee_id: Number(assigneeId),
          priority,
          due_date: dueDate || undefined,
          related_project: project || undefined,
          approval_required: approvalRequired,
        }),
      });
      setTitle("");
      setDescription("");
      setInstructions("");
      setProject("");
      setShowCreate(false);
      await loadData();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create task");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Intelligent Work Tasks</h1>
          <p className="text-sm text-muted-foreground">
            Assign deliverables, track progress percentages, unblock teams, and review completed work.
          </p>
        </div>
        {canCreate && (
          <Button onClick={() => setShowCreate(!showCreate)}>
            <Plus className="h-4 w-4" />
            {showCreate ? "Close Form" : "Create & Assign Task"}
          </Button>
        )}
      </div>

      {canCreate && showCreate && (
        <Card>
          <CardHeader>
            <CardTitle>New Task Assignment</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreateTask} className="grid gap-3 text-sm sm:grid-cols-2">
              {error && (
                <div className="sm:col-span-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {error}
                </div>
              )}
              <Input required placeholder="Task Title" value={title} onChange={(e) => setTitle(e.target.value)} />
              <Input placeholder="Related Project (optional)" value={project} onChange={(e) => setProject(e.target.value)} />
              <Select value={deptId} onChange={(e) => setDeptId(e.target.value)}>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
              <Select value={assigneeId} onChange={(e) => setAssigneeId(e.target.value)}>
                {employees.map((emp) => (
                  <option key={emp.id} value={emp.id}>
                    {emp.full_name} ({emp.department_name} · {emp.designation})
                  </option>
                ))}
              </Select>
              <Select value={priority} onChange={(e) => setPriority(e.target.value)}>
                {["Low", "Medium", "High", "Critical"].map((p) => (
                  <option key={p} value={p}>{p} Priority</option>
                ))}
              </Select>
              <Input type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />
              <Textarea
                required
                className="sm:col-span-2"
                placeholder="Task description..."
                value={description}
                onChange={(e) => setDescription(e.target.value)}
              />
              <Textarea
                className="sm:col-span-2 min-h-[60px]"
                placeholder="Execution instructions & acceptance criteria (optional)..."
                value={instructions}
                onChange={(e) => setInstructions(e.target.value)}
              />
              <label className="flex items-center gap-2 text-xs">
                <input
                  type="checkbox"
                  checked={approvalRequired}
                  onChange={(e) => setApprovalRequired(e.target.checked)}
                />
                Require manager review & approval before completion
              </label>
              <div className="flex justify-end">
                <Button type="submit">Assign Task</Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Filters */}
      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-4">
          <Select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            {TASK_STATUSES.map((s) => (
              <option key={s} value={s}>{s}</option>
            ))}
          </Select>
          <Select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)}>
            <option value="">All Priorities</option>
            {["Low", "Medium", "High", "Critical"].map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </Select>
          <Select value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)}>
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </Select>
          <div className="flex gap-2">
            <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search tasks..." />
            <Button size="sm" variant="outline" onClick={loadData}>
              <Search className="h-4 w-4" />
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* Task Table */}
      <Card>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-muted/50 text-muted-foreground">
              <tr>
                <th className="px-4 py-3 font-medium">Task</th>
                <th className="px-4 py-3 font-medium">Assignee</th>
                <th className="px-4 py-3 font-medium">Department</th>
                <th className="px-4 py-3 font-medium">Priority</th>
                <th className="px-4 py-3 font-medium">Progress</th>
                <th className="px-4 py-3 font-medium">Due Date</th>
                <th className="px-4 py-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {tasks.map((t) => (
                <tr key={t.id} className="hover:bg-muted/30">
                  <td className="px-4 py-3">
                    <Link href={`/tasks/${t.id}`} className="font-semibold text-sm text-primary hover:underline">
                      {t.title}
                    </Link>
                    <div className="text-[11px] text-muted-foreground">
                      {t.task_number} {t.related_project ? `· ${t.related_project}` : ""}
                    </div>
                  </td>
                  <td className="px-4 py-3">{t.assigned_to_name}</td>
                  <td className="px-4 py-3">{t.department_name}</td>
                  <td className="px-4 py-3"><StatusBadge status={t.priority} /></td>
                  <td className="px-4 py-3 w-32">
                    <div className="flex items-center gap-2">
                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-muted">
                        <div className="h-full bg-primary" style={{ width: `${t.progress_percent}%` }} />
                      </div>
                      <span className="font-semibold">{t.progress_percent}%</span>
                    </div>
                  </td>
                  <td className="px-4 py-3">{formatDate(t.due_date)}</td>
                  <td className="px-4 py-3"><StatusBadge status={t.status} /></td>
                </tr>
              ))}
              {tasks.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-muted-foreground">
                    No tasks match your current filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
