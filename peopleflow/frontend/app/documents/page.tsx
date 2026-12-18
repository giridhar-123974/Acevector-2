"use client";

import React, { useEffect, useState } from "react";
import { Calendar, FileText, Lock, Receipt } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatCurrency, formatDate } from "@/lib/utils";
import type {
  DocumentRequest,
  PayrollCalendarEvent,
  PayrollQuery,
  PayrollRecord,
} from "@/types";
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

export default function DocumentsAndPayrollPage() {
  const { hasPermission } = useAuth();
  const canManagePayroll = hasPermission("payroll:manage_queries");
  const canManageDocs = hasPermission("documents:manage");

  const [payslips, setPayslips] = useState<PayrollRecord[]>([]);
  const [calendar, setCalendar] = useState<PayrollCalendarEvent[]>([]);
  const [queries, setQueries] = useState<PayrollQuery[]>([]);
  const [docReqs, setDocReqs] = useState<DocumentRequest[]>([]);

  // Forms
  const [qType, setQType] = useState("payslip_issue");
  const [qPeriod, setQPeriod] = useState("2026-11");
  const [qSubject, setQSubject] = useState("");
  const [qDesc, setQDesc] = useState("");
  const [docType, setDocType] = useState("experience_letter");
  const [docPurpose, setDocPurpose] = useState("");

  const loadAll = async () => {
    const [p, cal, pq, dr] = await Promise.all([
      apiRequest<PayrollRecord[]>("/payroll/payslips"),
      apiRequest<PayrollCalendarEvent[]>("/payroll/calendar"),
      apiRequest<PayrollQuery[]>("/payroll/queries"),
      apiRequest<DocumentRequest[]>("/payroll/documents"),
    ]);
    setPayslips(p);
    setCalendar(cal);
    setQueries(pq);
    setDocReqs(dr);
  };

  useEffect(() => {
    loadAll();
  }, []);

  const submitQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/payroll/queries", {
      method: "POST",
      body: JSON.stringify({
        query_type: qType,
        pay_period: qPeriod,
        subject: qSubject,
        description: qDesc,
      }),
    });
    setQSubject("");
    setQDesc("");
    await loadAll();
  };

  const submitDocRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    await apiRequest("/payroll/documents", {
      method: "POST",
      body: JSON.stringify({
        document_type: docType,
        purpose: docPurpose || undefined,
      }),
    });
    setDocPurpose("");
    await loadAll();
  };

  const resolvePayrollQuery = async (id: number) => {
    const notes = window.prompt("Resolution notes:", "Verified calculation with Payroll ledger.");
    if (!notes) return;
    await apiRequest(`/payroll/queries/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: "Resolved", resolution_notes: notes }),
    });
    await loadAll();
  };

  const issueDocument = async (id: number) => {
    await apiRequest(`/payroll/documents/${id}`, {
      method: "PATCH",
      body: JSON.stringify({ status: "Issued" }),
    });
    await loadAll();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Payroll Support & Employee Documents</h1>
          <p className="text-sm text-muted-foreground">
            Read-only synthetic payslip view, payroll calendar, deduction queries, and HR document requests.
          </p>
        </div>
        <div className="inline-flex items-center gap-1.5 rounded-full border border-border bg-card px-3 py-1 text-xs text-muted-foreground">
          <Lock className="h-3.5 w-3.5 text-primary" />
          Owner & Payroll-Restricted Access
        </div>
      </div>

      {/* Synthetic Payslips & Calendar */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Receipt className="h-4 w-4 text-primary" />
              My Payslips (Read-Only Synthetic Data)
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3">
            {payslips.map((ps) => (
              <div key={ps.id} className="rounded-lg border border-border p-4 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <span className="text-sm font-bold">Pay Period: {ps.pay_period}</span>
                    <span className="ml-2 text-muted-foreground">Paid {formatDate(ps.pay_date)}</span>
                  </div>
                  <span className="rounded bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-700 dark:bg-blue-950/60 dark:text-blue-300">
                    {ps.source_system}
                  </span>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  <div>
                    <div className="text-muted-foreground">Basic Pay</div>
                    <div className="font-semibold">{formatCurrency(ps.basic_pay, ps.currency)}</div>
                  </div>
                  <div>
                    <div className="text-muted-foreground">Gross Pay</div>
                    <div className="font-semibold">{formatCurrency(ps.gross_pay, ps.currency)}</div>
                  </div>
                  <div>
                    <div className="text-muted-foreground">Tax + PF</div>
                    <div className="font-semibold">{formatCurrency(ps.tax_deduction + ps.provident_fund, ps.currency)}</div>
                  </div>
                  <div>
                    <div className="text-muted-foreground">Net Pay</div>
                    <div className="font-bold text-emerald-600">{formatCurrency(ps.net_pay, ps.currency)}</div>
                  </div>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Calendar className="h-4 w-4 text-primary" />
              Payroll Calendar
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2.5 text-xs">
            {calendar.map((ev) => (
              <div key={ev.id} className="rounded-lg border border-border p-3">
                <div className="flex items-center justify-between">
                  <span className="font-semibold">{ev.pay_period}</span>
                  <StatusBadge status={ev.status} />
                </div>
                <p className="mt-1 text-muted-foreground">Cutoff: {formatDate(ev.cutoff_date)}</p>
                <p className="text-muted-foreground">Salary Credit: {formatDate(ev.salary_credit_date)}</p>
              </div>
            ))}
          </CardContent>
        </Card>
      </div>

      {/* Queries and Document Requests */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Submit Payroll / Deduction Query</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={submitQuery} className="space-y-3 text-sm">
              <div className="grid grid-cols-2 gap-3">
                <Select value={qType} onChange={(e) => setQType(e.target.value)}>
                  <option value="payslip_issue">Payslip Issue</option>
                  <option value="deduction_query">Salary Deduction Query</option>
                  <option value="reimbursement">Reimbursement Tracking</option>
                  <option value="tax_document">Tax Document Query</option>
                </Select>
                <Input value={qPeriod} onChange={(e) => setQPeriod(e.target.value)} placeholder="Pay period (2026-11)" />
              </div>
              <Input required value={qSubject} onChange={(e) => setQSubject(e.target.value)} placeholder="Subject" />
              <Textarea required value={qDesc} onChange={(e) => setQDesc(e.target.value)} placeholder="Describe your payroll query..." />
              <Button type="submit">Submit Payroll Query</Button>
            </form>

            <div className="space-y-2 border-t border-border pt-3">
              <div className="text-xs font-semibold">Payroll Queries ({queries.length})</div>
              {queries.map((q) => (
                <div key={q.id} className="rounded-lg border border-border p-3 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold">
                      {q.query_number} · {q.subject}
                    </span>
                    <StatusBadge status={q.status} />
                  </div>
                  <p className="mt-1 text-muted-foreground">
                    {q.employee_name} · {q.query_type} {q.pay_period ? `(${q.pay_period})` : ""}
                  </p>
                  {q.resolution_notes && <p className="mt-1 text-emerald-700 dark:text-emerald-300">{q.resolution_notes}</p>}
                  {canManagePayroll && q.status !== "Resolved" && (
                    <Button size="sm" variant="outline" className="mt-2" onClick={() => resolvePayrollQuery(q.id)}>
                      Resolve Query
                    </Button>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-primary" />
              Official Employee Documents
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <form onSubmit={submitDocRequest} className="space-y-3 text-sm">
              <Select value={docType} onChange={(e) => setDocType(e.target.value)}>
                <option value="experience_letter">Experience Letter</option>
                <option value="relieving_letter">Relieving Letter</option>
                <option value="tax_statement">Tax Document / Statement</option>
                <option value="employment_verification">Employment Verification</option>
              </Select>
              <Input
                value={docPurpose}
                onChange={(e) => setDocPurpose(e.target.value)}
                placeholder="Purpose (e.g. Visa application, Bank loan)"
              />
              <Button type="submit">Request Document</Button>
            </form>

            <div className="space-y-2 border-t border-border pt-3">
              <div className="text-xs font-semibold">Document Requests ({docReqs.length})</div>
              {docReqs.map((d) => (
                <div key={d.id} className="rounded-lg border border-border p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold">
                      {d.request_number} · {d.document_type.replaceAll("_", " ")}
                    </span>
                    <StatusBadge status={d.status} />
                  </div>
                  <p className="mt-1 text-muted-foreground">
                    {d.employee_name} · {d.purpose || "Standard request"}
                  </p>
                  {d.issued_document_ref && (
                    <p className="mt-1 font-medium text-emerald-600">Ref: {d.issued_document_ref}</p>
                  )}
                  {canManageDocs && d.status !== "Issued" && (
                    <Button size="sm" variant="outline" className="mt-2" onClick={() => issueDocument(d.id)}>
                      Issue Document
                    </Button>
                  )}
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
