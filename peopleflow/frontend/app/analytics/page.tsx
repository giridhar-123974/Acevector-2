"use client";

import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiRequest, getToken } from "@/services/api";
import type { AnalyticsSummary, Department } from "@/types";
import { Button, Card, CardContent, CardHeader, CardTitle, Input, Select } from "@/components/ui/primitives";

const CHART_COLORS = ["#172554", "#4F46E5", "#15803D", "#D97706", "#0EA5E9", "#DC2626"];
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export default function AnalyticsPage() {
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [deptId, setDeptId] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const loadAnalytics = async () => {
    const params = new URLSearchParams();
    if (deptId) params.set("department_id", deptId);
    if (dateFrom) params.set("date_from", dateFrom);
    if (dateTo) params.set("date_to", dateTo);

    const [sum, depts] = await Promise.all([
      apiRequest<AnalyticsSummary>(`/analytics/summary?${params.toString()}`),
      apiRequest<Department[]>("/departments"),
    ]);
    setData(sum);
    setDepartments(depts);
  };

  useEffect(() => {
    loadAnalytics();
  }, [deptId, dateFrom, dateTo]);

  const downloadCsv = async (reportType: "tasks" | "requests") => {
    const token = getToken();
    const res = await fetch(`${API_BASE}/analytics/export.csv?report_type=${reportType}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `peopleflow_${reportType}_report.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const downloadPdf = async () => {
    const token = getToken();
    const params = new URLSearchParams();
    if (deptId) params.set("department_id", deptId);
    if (dateFrom) params.set("date_from", dateFrom);
    if (dateTo) params.set("date_to", dateTo);
    const res = await fetch(`${API_BASE}/analytics/export.pdf?${params.toString()}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "peopleflow_operations_report.pdf";
    a.click();
    URL.revokeObjectURL(url);
  };

  if (!data) {
    return <div className="text-sm text-muted-foreground">Loading live database analytics...</div>;
  }

  const kpis = [
    { label: "Total Work Tasks", value: data.total_tasks },
    { label: "Task Completion Rate", value: `${data.task_completion_rate_pct}%` },
    { label: "Blocked / Overdue Tasks", value: `${data.blocked_tasks} / ${data.overdue_tasks}` },
    { label: "Avg Task Completion (hrs)", value: data.avg_task_completion_hours },
    { label: "Total Requests", value: data.total_requests },
    { label: "Avg Resolution (hrs)", value: data.avg_resolution_time_hours },
    { label: "AI Routing Accuracy", value: `${data.ai_classification_accuracy_pct}%` },
    { label: "Onboarding Completion", value: `${data.onboarding_completion_rate_pct}%` },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Operations Analytics & Reports</h1>
          <p className="text-sm text-muted-foreground">
            Filterable metrics calculated strictly from live database task, request, approval, and onboarding records.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => downloadCsv("tasks")}>
            <Download className="h-4 w-4" />
            Export Tasks CSV
          </Button>
          <Button variant="outline" size="sm" onClick={() => downloadCsv("requests")}>
            <Download className="h-4 w-4" />
            Export Requests CSV
          </Button>
          <Button size="sm" className="bg-[#0F766E] text-white hover:bg-[#0D665F]" onClick={downloadPdf}>
            <Download className="h-4 w-4" />
            Export PDF Report
          </Button>
        </div>
      </div>

      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-3">
          <Select value={deptId} onChange={(e) => setDeptId(e.target.value)}>
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </Select>
          <Input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} title="From Date" />
          <Input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} title="To Date" />
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {kpis.map((kpi) => (
          <Card key={kpi.label}>
            <CardContent className="p-4">
              <div className="text-xs font-medium text-muted-foreground">{kpi.label}</div>
              <div className="mt-1 text-2xl font-bold text-primary">{kpi.value}</div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Tasks by Department</CardTitle></CardHeader>
          <CardContent className="h-72">
            {data.task_department_distribution.length === 0 ? (
              <p className="text-xs text-muted-foreground">No task records for current filters.</p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={data.task_department_distribution}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="department" tick={{ fontSize: 12 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#172554" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>Task Status Distribution</CardTitle></CardHeader>
          <CardContent className="h-72">
            {data.task_status_distribution.length === 0 ? (
              <p className="text-xs text-muted-foreground">No task status data for current filters.</p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={data.task_status_distribution} dataKey="count" nameKey="status" cx="50%" cy="50%" outerRadius={90} label>
                    {data.task_status_distribution.map((_entry, index) => (
                      <Cell key={index} fill={CHART_COLORS[index % CHART_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
