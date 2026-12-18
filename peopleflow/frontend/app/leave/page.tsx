"use client";

import React, { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { CalendarDays, Check, X } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDate } from "@/lib/utils";
import type { HolidayItem, LeaveBalance, LeaveRequestItem } from "@/types";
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

const leaveSchema = z.object({
  leave_type: z.enum(["Annual", "Sick", "Casual", "Parental"]),
  start_date: z.string().min(1, "Start date is required"),
  end_date: z.string().min(1, "End date is required"),
  reason: z.string().min(3, "Reason must be at least 3 characters"),
});

type LeaveFormValues = z.infer<typeof leaveSchema>;

export default function LeavePage() {
  const { hasPermission } = useAuth();
  const canApprove = hasPermission("leave:approve");

  const [balances, setBalances] = useState<LeaveBalance[]>([]);
  const [holidays, setHolidays] = useState<HolidayItem[]>([]);
  const [myLeaves, setMyLeaves] = useState<LeaveRequestItem[]>([]);
  const [teamLeaves, setTeamLeaves] = useState<LeaveRequestItem[]>([]);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<LeaveFormValues>({
    resolver: zodResolver(leaveSchema),
    defaultValues: { leave_type: "Annual" },
  });

  const loadData = async () => {
    const [b, h, mine] = await Promise.all([
      apiRequest<LeaveBalance[]>("/leave/balances"),
      apiRequest<HolidayItem[]>("/leave/holidays"),
      apiRequest<LeaveRequestItem[]>("/leave"),
    ]);
    setBalances(b);
    setHolidays(h);
    setMyLeaves(mine);
    if (canApprove) {
      const team = await apiRequest<LeaveRequestItem[]>("/leave?team=true");
      setTeamLeaves(team);
    }
  };

  useEffect(() => {
    loadData();
  }, [canApprove]);

  const onSubmit = async (values: LeaveFormValues) => {
    setServerError(null);
    try {
      await apiRequest("/leave", {
        method: "POST",
        body: JSON.stringify(values),
      });
      reset({ leave_type: "Annual", start_date: "", end_date: "", reason: "" });
      await loadData();
    } catch (err) {
      setServerError(err instanceof Error ? err.message : "Failed to apply for leave");
    }
  };

  const handleDecision = async (leaveId: number, decision: "Approved" | "Rejected") => {
    const comment = decision === "Rejected" ? window.prompt("Rejection reason:", "Team capacity conflict") : "Approved";
    if (decision === "Rejected" && !comment) return;
    await apiRequest(`/leave/${leaveId}/decide`, {
      method: "POST",
      body: JSON.stringify({ decision, comment: comment || "" }),
    });
    await loadData();
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Leave Management</h1>
        <p className="text-sm text-muted-foreground">
          Check balances, view holiday calendar, and submit or approve leave requests.
        </p>
      </div>

      {/* Balances */}
      <div className="grid gap-4 sm:grid-cols-3">
        {balances.map((b) => (
          <Card key={b.id}>
            <CardContent className="p-4">
              <div className="text-xs font-medium text-muted-foreground">{b.leave_type} Leave ({b.year})</div>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="text-2xl font-bold text-primary">{b.available_days}</span>
                <span className="text-xs text-muted-foreground">available / {b.allocated_days}</span>
              </div>
              <div className="mt-1 text-[11px] text-muted-foreground">
                Used: {b.used_days} · Pending: {b.pending_days}
              </div>
            </CardContent>
          </Card>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Apply Leave Form */}
        <Card>
          <CardHeader>
            <CardTitle>Apply for Leave</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit(onSubmit)} className="space-y-3 text-sm">
              {serverError && (
                <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {serverError}
                </div>
              )}
              <div>
                <label className="text-xs font-medium">Leave Category</label>
                <Select {...register("leave_type")}>
                  <option value="Annual">Annual Leave</option>
                  <option value="Sick">Sick Leave</option>
                  <option value="Casual">Casual Leave</option>
                  <option value="Parental">Parental Leave</option>
                </Select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-xs font-medium">Start Date</label>
                  <Input type="date" {...register("start_date")} />
                  {errors.start_date && <p className="mt-1 text-xs text-red-600">{errors.start_date.message}</p>}
                </div>
                <div>
                  <label className="text-xs font-medium">End Date</label>
                  <Input type="date" {...register("end_date")} />
                  {errors.end_date && <p className="mt-1 text-xs text-red-600">{errors.end_date.message}</p>}
                </div>
              </div>
              <div>
                <label className="text-xs font-medium">Reason</label>
                <Textarea {...register("reason")} placeholder="Brief reason for leave..." />
                {errors.reason && <p className="mt-1 text-xs text-red-600">{errors.reason.message}</p>}
              </div>
              <Button type="submit" disabled={isSubmitting}>
                {isSubmitting ? "Submitting..." : "Submit Leave Request"}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Holiday Calendar */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <CalendarDays className="h-4 w-4 text-primary" />
              Company Holiday Calendar
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {holidays.map((h) => (
              <div key={h.id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-xs">
                <span className="font-medium">{h.name}</span>
                <span className="text-muted-foreground">{formatDate(h.holiday_date)}</span>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Team Approvals (Managers / HR) */}
      {canApprove && teamLeaves.filter((l) => l.status === "Pending Approval").length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Team Leave Requests Awaiting Approval</CardTitle>
          </CardHeader>
          <CardContent className="space-y-2">
            {teamLeaves
              .filter((l) => l.status === "Pending Approval")
              .map((lr) => (
                <div key={lr.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border p-3 text-xs">
                  <div>
                    <p className="font-semibold">
                      {lr.employee_name} · {lr.leave_type} ({lr.total_days} working day(s))
                    </p>
                    <p className="text-muted-foreground">
                      {formatDate(lr.start_date)} to {formatDate(lr.end_date)} — {lr.reason}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => handleDecision(lr.id, "Approved")}>
                      <Check className="h-3.5 w-3.5" />
                      Approve
                    </Button>
                    <Button size="sm" variant="danger" onClick={() => handleDecision(lr.id, "Rejected")}>
                      <X className="h-3.5 w-3.5" />
                      Reject
                    </Button>
                  </div>
                </div>
              ))}
          </CardContent>
        </Card>
      )}

      {/* Leave History */}
      <Card>
        <CardHeader>
          <CardTitle>My Leave History</CardTitle>
        </CardHeader>
        <CardContent className="space-y-2">
          {myLeaves.length === 0 ? (
            <p className="text-xs text-muted-foreground">No leave applications yet.</p>
          ) : (
            myLeaves.map((lr) => (
              <div key={lr.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border p-3 text-xs">
                <div>
                  <p className="font-semibold">
                    {lr.leave_type} · {lr.total_days} day(s) ({formatDate(lr.start_date)} – {formatDate(lr.end_date)})
                  </p>
                  <p className="text-muted-foreground">
                    {lr.reason}
                    {lr.approval_comment ? ` · Reviewer note: ${lr.approval_comment}` : ""}
                  </p>
                </div>
                <StatusBadge status={lr.status} />
              </div>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
