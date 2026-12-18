"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Send, Sparkles } from "lucide-react";
import { apiRequest } from "@/services/api";
import type { ClassificationPreview, EmployeeRequest } from "@/types";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Select,
  Textarea,
} from "@/components/ui/primitives";

const DEPARTMENTS = [
  "",
  "HR",
  "IT",
  "Admin",
  "Finance",
  "Payroll",
  "Learning and Development",
];

export default function NewRequestPage() {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [deptOverride, setDeptOverride] = useState("");
  const [priorityOverride, setPriorityOverride] = useState("");
  const [preview, setPreview] = useState<ClassificationPreview | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (message.trim().length < 6) {
      setPreview(null);
      return;
    }
    const timer = setTimeout(() => {
      apiRequest<ClassificationPreview>("/requests/classify-preview", {
        method: "POST",
        body: JSON.stringify({ message: message.trim() }),
      })
        .then(setPreview)
        .catch(() => {});
    }, 300);
    return () => clearTimeout(timer);
  }, [message]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await apiRequest<EmployeeRequest>("/requests", {
        method: "POST",
        body: JSON.stringify({
          title: title.trim() || undefined,
          message: message.trim(),
          department_override: deptOverride || undefined,
          priority_override: priorityOverride || undefined,
        }),
      });
      router.push("/requests");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit request");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Create Smart Request</h1>
        <p className="text-sm text-muted-foreground">
          Enter your request naturally—PeopleFlow automatically routes it, assigns approvals if needed, and creates a ticket.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Request Details</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit} className="space-y-4">
            {error && (
              <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                {error}
              </div>
            )}
            <div className="space-y-1.5">
              <label className="text-xs font-medium">Optional Short Title</label>
              <Input
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Auto-generated from your message if left blank"
              />
            </div>
            <div className="space-y-1.5">
              <label className="text-xs font-medium">What do you need help with?</label>
              <Textarea
                required
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder='Examples: "I need a laptop for my new project." or "I want reimbursement for my client travel hotel bill."'
                className="min-h-[120px]"
              />
            </div>

            {preview && (
              <div className="rounded-lg border border-primary/20 bg-primary/5 p-3 text-xs space-y-1">
                <div className="flex items-center gap-1.5 font-semibold text-primary">
                  <Sparkles className="h-3.5 w-3.5" />
                  Live Classification ({Math.round(preview.confidence * 100)}% confidence · {preview.provider_used})
                </div>
                <p>
                  Department: <strong>{preview.department}</strong> · Category: <strong>{preview.category}</strong> · Priority:{" "}
                  <strong>{preview.priority}</strong>
                </p>
                <p className="text-muted-foreground">{preview.reason}</p>
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="text-xs font-medium">Department Override (Optional)</label>
                <Select value={deptOverride} onChange={(e) => setDeptOverride(e.target.value)}>
                  {DEPARTMENTS.map((d) => (
                    <option key={d || "auto"} value={d}>
                      {d ? d : "Auto-detect via AI"}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-medium">Priority Override (Optional)</label>
                <Select value={priorityOverride} onChange={(e) => setPriorityOverride(e.target.value)}>
                  <option value="">Auto-detect via AI</option>
                  <option value="Low">Low</option>
                  <option value="Normal">Normal</option>
                  <option value="High">High</option>
                  <option value="Urgent">Urgent</option>
                </Select>
              </div>
            </div>

            <Button type="submit" size="lg" className="w-full" disabled={submitting || message.trim().length < 4}>
              <Send className="h-4 w-4" />
              {submitting ? "Creating Ticket..." : "Submit Request"}
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
