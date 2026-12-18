"use client";

import React, { useEffect, useState } from "react";
import { Check, Clock, X } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDateTime } from "@/lib/utils";
import type { ApprovalRecord } from "@/types";
import { Button, Card, CardContent, CardHeader, CardTitle, StatusBadge } from "@/components/ui/primitives";

export default function ApprovalsPage() {
  const { hasPermission } = useAuth();
  const canSweep = hasPermission("workflows:manage");
  const [approvals, setApprovals] = useState<ApprovalRecord[]>([]);
  const [filter, setFilter] = useState("Pending");

  const loadApprovals = async () => {
    const query = filter ? `?status=${filter}` : "";
    const data = await apiRequest<ApprovalRecord[]>(`/approvals${query}`);
    setApprovals(data);
  };

  useEffect(() => {
    loadApprovals();
  }, [filter]);

  const handleDecision = async (id: number, decision: "Approved" | "Rejected") => {
    const note = window.prompt(
      decision === "Approved" ? "Approval comments (optional):" : "Rejection reason (required):",
      decision === "Approved" ? "Approved" : ""
    );
    if (decision === "Rejected" && !note) return;
    await apiRequest(`/approvals/${id}/decide`, {
      method: "POST",
      body: JSON.stringify({
        decision,
        comments: note || undefined,
        rejection_reason: decision === "Rejected" ? note : undefined,
      }),
    });
    await loadApprovals();
  };

  const handleSlaSweep = async () => {
    const res = await apiRequest<{ reminded: number; escalated: number }>("/approvals/sla-sweep", {
      method: "POST",
    });
    alert(`SLA sweep complete: ${res.reminded} reminders, ${res.escalated} escalations.`);
    await loadApprovals();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Approval Queue</h1>
          <p className="text-sm text-muted-foreground">
            Human-in-the-loop approvals for hardware, software access, reimbursements, and documents.
          </p>
        </div>
        <div className="flex gap-2">
          {["Pending", "Approved", "Rejected", ""].map((st) => (
            <Button
              key={st || "all"}
              size="sm"
              variant={filter === st ? "primary" : "outline"}
              onClick={() => setFilter(st)}
            >
              {st || "All"}
            </Button>
          ))}
          {canSweep && (
            <Button size="sm" variant="secondary" onClick={handleSlaSweep}>
              <Clock className="h-3.5 w-3.5" />
              Run SLA Sweep
            </Button>
          )}
        </div>
      </div>

      <div className="space-y-3">
        {approvals.length === 0 ? (
          <Card>
            <CardContent className="p-8 text-center text-sm text-muted-foreground">
              No approvals matching the selected filter.
            </CardContent>
          </Card>
        ) : (
          approvals.map((app) => (
            <Card key={app.id}>
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <CardTitle className="text-sm">
                    {app.ticket_number || `${app.entity_type} #${app.entity_id}`}: {app.ticket_title}
                  </CardTitle>
                  <StatusBadge status={app.status} />
                </div>
              </CardHeader>
              <CardContent className="flex flex-wrap items-center justify-between gap-4 text-xs">
                <div className="space-y-1 text-muted-foreground">
                  <p>
                    Requester: <strong className="text-foreground">{app.requester_name}</strong> · Approver:{" "}
                    <strong className="text-foreground">{app.approver_name}</strong> · Step {app.step_order}
                  </p>
                  <p>
                    Created {formatDateTime(app.created_at)} · SLA Due {formatDateTime(app.due_at)}
                  </p>
                  {app.comments && <p className="text-foreground">Comment: {app.comments}</p>}
                  {app.rejection_reason && <p className="text-red-600">Rejection: {app.rejection_reason}</p>}
                </div>
                {app.status === "Pending" && (
                  <div className="flex gap-2">
                    <Button size="sm" onClick={() => handleDecision(app.id, "Approved")}>
                      <Check className="h-3.5 w-3.5" />
                      Approve
                    </Button>
                    <Button size="sm" variant="danger" onClick={() => handleDecision(app.id, "Rejected")}>
                      <X className="h-3.5 w-3.5" />
                      Reject
                    </Button>
                  </div>
                )}
              </CardContent>
            </Card>
          ))
        )}
      </div>
    </div>
  );
}
