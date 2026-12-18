"use client";

import React, { useEffect, useState } from "react";
import { Cpu, GitBranch, Plug, ScrollText } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDateTime } from "@/lib/utils";
import { Button, Card, CardContent, CardHeader, CardTitle, StatusBadge } from "@/components/ui/primitives";

interface IntegrationItem {
  id: number;
  code: string;
  name: string;
  category: string;
  adapter_type: string;
  mode: string;
  connection_status: string;
  last_checked_at?: string | null;
}

interface WorkflowItem {
  id: number;
  code: string;
  name: string;
  request_category: string;
  escalation_hours: number;
  steps: { id: number; step_order: number; step_name: string; approver_type: string; approver_role_code?: string | null }[];
}

interface AuditItem {
  id: number;
  actor_email?: string | null;
  actor_role?: string | null;
  action: string;
  entity_type: string;
  summary: string;
  created_at: string;
}

export default function SettingsPage() {
  const { hasPermission } = useAuth();
  const canIntegrations = hasPermission("integrations:read") || hasPermission("integrations:manage");
  const canManageIntegrations = hasPermission("integrations:manage");
  const canWorkflows = hasPermission("workflows:read") || hasPermission("workflows:manage");
  const canAudit = hasPermission("audit:read");

  const [integrations, setIntegrations] = useState<IntegrationItem[]>([]);
  const [workflows, setWorkflows] = useState<WorkflowItem[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditItem[]>([]);
  const [mcpTools, setMcpTools] = useState<{ tool_name: string; description: string }[]>([]);
  const [execResult, setExecResult] = useState<string | null>(null);

  useEffect(() => {
    if (canIntegrations) {
      apiRequest<IntegrationItem[]>("/integrations").then(setIntegrations).catch(() => {});
      apiRequest<{ tools: { tool_name: string; description: string }[] }>("/integrations/mcp/tools")
        .then((res) => setMcpTools(res.tools))
        .catch(() => {});
    }
    if (canWorkflows) {
      apiRequest<WorkflowItem[]>("/workflows").then(setWorkflows).catch(() => {});
    }
    if (canAudit) {
      apiRequest<AuditItem[]>("/audit?limit=30").then(setAuditLogs).catch(() => {});
    }
  }, [canIntegrations, canWorkflows, canAudit]);

  const testIntegration = async (code: string) => {
    const res = await apiRequest<{ status: string; response_payload: unknown }>(`/integrations/${code}/execute`, {
      method: "POST",
      body: JSON.stringify({ action: "health_ping", payload: { source: "settings_ui" } }),
    });
    setExecResult(`${code}: ${res.status} — ${JSON.stringify(res.response_payload)}`);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Platform Settings & Administration</h1>
        <p className="text-sm text-muted-foreground">
          Configurable approval workflows, enterprise integration adapters, MCP tools, and audit trail.
        </p>
      </div>

      {!canIntegrations && !canWorkflows && !canAudit && (
        <Card>
          <CardContent className="p-6 text-sm text-muted-foreground">
            Workflow, integration, and audit configuration are restricted to HR Managers and Super Administrators.
            Visit your <a href="/profile" className="text-primary underline">Profile</a> or{" "}
            <a href="/notifications" className="text-primary underline">Notification Preferences</a> to manage personal settings.
          </CardContent>
        </Card>
      )}

      {canIntegrations && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Plug className="h-4 w-4 text-primary" />
              Integrations & Mock/Live Adapters
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-xs">
            {execResult && (
              <div className="rounded-lg border border-border bg-muted/50 p-3 font-mono text-[11px]">
                {execResult}
              </div>
            )}
            <div className="grid gap-3 md:grid-cols-2">
              {integrations.map((intg) => (
                <div key={intg.id} className="flex items-center justify-between rounded-lg border border-border p-3">
                  <div>
                    <div className="font-semibold text-sm">{intg.name}</div>
                    <div className="text-muted-foreground">
                      {intg.category} · Mode: <strong>{intg.mode}</strong>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={intg.connection_status} />
                    {canManageIntegrations && (
                      <Button size="sm" variant="outline" onClick={() => testIntegration(intg.code)}>
                        Test Adapter
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
            {mcpTools.length > 0 && (
              <div className="border-t border-border pt-3">
                <div className="mb-2 flex items-center gap-1.5 font-semibold">
                  <Cpu className="h-3.5 w-3.5 text-primary" />
                  MCP-Compatible Action Registry
                </div>
                <div className="grid gap-2 md:grid-cols-3">
                  {mcpTools.map((t) => (
                    <div key={t.tool_name} className="rounded-lg border border-border p-2.5">
                      <div className="font-mono font-semibold text-primary">{t.tool_name}</div>
                      <div className="mt-1 text-muted-foreground">{t.description}</div>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {canWorkflows && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <GitBranch className="h-4 w-4 text-primary" />
              Configured Approval Workflows ({workflows.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="grid gap-3 md:grid-cols-2 text-xs">
            {workflows.map((wf) => (
              <div key={wf.id} className="rounded-lg border border-border p-3">
                <div className="font-semibold text-sm">{wf.name}</div>
                <div className="text-muted-foreground">
                  Category: {wf.request_category} · Escalation SLA: {wf.escalation_hours}h
                </div>
                <div className="mt-2 space-y-1">
                  {wf.steps.map((s) => (
                    <div key={s.id} className="rounded bg-muted/50 px-2 py-1">
                      Step {s.step_order}: {s.step_name} ({s.approver_role_code || s.approver_type})
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}

      {canAudit && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ScrollText className="h-4 w-4 text-primary" />
              Recent Security & Compliance Audit Logs
            </CardTitle>
          </CardHeader>
          <CardContent className="max-h-96 space-y-2 overflow-y-auto text-xs">
            {auditLogs.map((log) => (
              <div key={log.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border p-2.5">
                <div>
                  <span className="font-mono font-semibold text-primary">{log.action}</span>
                  <span className="ml-2">{log.summary}</span>
                </div>
                <div className="text-muted-foreground">
                  {log.actor_email || "system"} ({log.actor_role || "sys"}) · {formatDateTime(log.created_at)}
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
