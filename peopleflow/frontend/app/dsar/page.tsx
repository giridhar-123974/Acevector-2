"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Lock, ShieldCheck } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDateTime } from "@/lib/utils";
import type { DsarRecord } from "@/types";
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

export default function DsarPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("dsar:manage");
  const canDeliver = hasPermission("dsar:deliver");

  const [dsars, setDsars] = useState<DsarRecord[]>([]);
  const [category, setCategory] = useState("access");
  const [jurisdiction, setJurisdiction] = useState("Configurable Default (30 days)");
  const [deadlineDays, setDeadlineDays] = useState("30");
  const [scope, setScope] = useState("");
  const [error, setError] = useState<string | null>(null);

  const loadDsars = async () => {
    const data = await apiRequest<DsarRecord[]>("/dsar");
    setDsars(data);
  };

  useEffect(() => {
    loadDsars();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/dsar", {
        method: "POST",
        body: JSON.stringify({
          request_category: category,
          jurisdiction,
          legal_deadline_days: Number(deadlineDays) || 30,
          scope_details: scope,
        }),
      });
      setScope("");
      await loadDsars();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit DSAR");
    }
  };

  const handleVerifyIdentity = async (id: number) => {
    await apiRequest(`/dsar/${id}/verify-identity`, {
      method: "POST",
      body: JSON.stringify({ verified: true, notes: "Identity verified by Privacy Officer." }),
    });
    await loadDsars();
  };

  const handleHumanReview = async (id: number) => {
    const redaction = window.prompt(
      "Enter redaction & collection notes:",
      "Collected HRMS, Payroll, and SSO exports; redacted third-party internal comments."
    );
    if (!redaction) return;
    await apiRequest(`/dsar/${id}`, {
      method: "PATCH",
      body: JSON.stringify({
        status: "Approved for Delivery",
        collected_summary: "Verified personal data package compiled across registered data sources.",
        redaction_notes: redaction,
        mark_human_reviewed: true,
      }),
    });
    await loadDsars();
  };

  const handleDeliver = async (id: number) => {
    await apiRequest(`/dsar/${id}/deliver`, { method: "POST" });
    await loadDsars();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">DSAR Privacy Management</h1>
          <p className="text-sm text-muted-foreground">
            Data Subject Access Requests with identity verification, data source tracking, mandatory human review, and secure delivery.
          </p>
        </div>
        <div className="inline-flex items-center gap-1.5 rounded-full border border-border bg-card px-3 py-1 text-xs text-muted-foreground">
          <Lock className="h-3.5 w-3.5 text-primary" />
          No Public URLs · Strict Privacy Controls
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-primary" />
            Submit Data Subject Access Request
          </CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleCreate} className="space-y-3 text-sm">
            {error && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                {error}
              </div>
            )}
            <div className="grid gap-3 sm:grid-cols-3">
              <Select value={category} onChange={(e) => setCategory(e.target.value)}>
                <option value="access">Personal Data Access</option>
                <option value="export">Portable Data Export</option>
                <option value="rectification">Data Rectification</option>
                <option value="erasure_review">Erasure Review</option>
                <option value="restriction">Processing Restriction</option>
              </Select>
              <Input
                value={jurisdiction}
                onChange={(e) => setJurisdiction(e.target.value)}
                placeholder="Jurisdiction"
              />
              <Input
                type="number"
                min={1}
                max={180}
                value={deadlineDays}
                onChange={(e) => setDeadlineDays(e.target.value)}
                placeholder="Legal Deadline (days)"
              />
            </div>
            <Textarea
              required
              value={scope}
              onChange={(e) => setScope(e.target.value)}
              placeholder="Specify the personal data categories or systems you are requesting access to..."
            />
            <Button type="submit">Submit DSAR</Button>
          </form>
        </CardContent>
      </Card>

      <div className="space-y-3">
        {dsars.map((d) => (
          <Card key={d.id}>
            <CardContent className="space-y-3 p-5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="text-sm font-bold">{d.reference_number}</span>
                  <span className="ml-2 text-muted-foreground">
                    {d.subject_name} ({d.subject_email}) · {d.request_category}
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <StatusBadge status={`ID: ${d.identity_verification_status}`} />
                  <StatusBadge status={d.status} />
                </div>
              </div>

              <p className="text-sm">{d.scope_details}</p>

              <div className="grid gap-2 sm:grid-cols-3 text-muted-foreground">
                <div>
                  <strong>Due Date:</strong> {formatDateTime(d.due_at)} ({d.legal_deadline_days}d · {d.jurisdiction})
                </div>
                <div>
                  <strong>Data Sources:</strong> {d.data_source_codes.join(", ") || "Pending"}
                </div>
                <div>
                  <strong>Delivery:</strong> {d.delivery_status}
                  {d.human_reviewed_at ? " · Human Reviewed" : " · Pending Human Review"}
                </div>
              </div>

              {d.redaction_notes && (
                <div className="rounded-lg border border-border bg-muted/40 p-2.5">
                  <strong>Redaction & Review Notes:</strong> {d.redaction_notes}
                </div>
              )}

              {(canManage || canDeliver) && d.status !== "Closed" && (
                <div className="flex flex-wrap gap-2 pt-1">
                  {canManage && d.identity_verification_status === "Pending" && (
                    <Button size="sm" variant="outline" onClick={() => handleVerifyIdentity(d.id)}>
                      Verify Subject Identity
                    </Button>
                  )}
                  {canManage && d.identity_verification_status === "Verified" && !d.human_reviewed_at && (
                    <Button size="sm" variant="outline" onClick={() => handleHumanReview(d.id)}>
                      Complete Collection, Redaction & Human Review
                    </Button>
                  )}
                  {canDeliver && d.human_reviewed_at && d.delivery_status !== "Securely Delivered" && (
                    <Button size="sm" onClick={() => handleDeliver(d.id)}>
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Securely Fulfill & Close DSAR
                    </Button>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
