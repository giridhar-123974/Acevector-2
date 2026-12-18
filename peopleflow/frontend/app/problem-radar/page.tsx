"use client";

import React, { useEffect, useState } from "react";
import { Activity, AlertTriangle, RefreshCw } from "lucide-react";
import { apiRequest } from "@/services/api";
import { formatDateTime } from "@/lib/utils";
import type { ProblemRadarSignal } from "@/types";
import { Button, Card, CardContent, CardHeader, CardTitle, StatusBadge } from "@/components/ui/primitives";

interface RadarResponse {
  generated_at: string;
  total_signals: number;
  high_severity_count: number;
  signals: ProblemRadarSignal[];
}

export default function ProblemRadarPage() {
  const [data, setData] = useState<RadarResponse | null>(null);
  const [loading, setLoading] = useState(true);

  const loadRadar = async () => {
    setLoading(true);
    try {
      const res = await apiRequest<RadarResponse>("/ai/problem-radar");
      setData(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadRadar();
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">AI ProblemRadar</h1>
          <p className="text-sm text-muted-foreground">
            Operational intelligence scanning live tickets, tasks, blockers, and approvals for systemic bottlenecks.
          </p>
        </div>
        <Button variant="outline" onClick={loadRadar} disabled={loading}>
          <RefreshCw className="h-4 w-4" />
          Re-scan Live Data
        </Button>
      </div>

      {data && (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-muted-foreground">Active Operational Signals</div>
                <div className="mt-1 text-2xl font-bold text-primary">{data.total_signals}</div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-muted-foreground">High Severity Clusters</div>
                <div className="mt-1 text-2xl font-bold text-red-600">{data.high_severity_count}</div>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="p-4">
                <div className="text-xs text-muted-foreground">Last Analyzed</div>
                <div className="mt-1 text-sm font-semibold">{formatDateTime(data.generated_at)}</div>
              </CardContent>
            </Card>
          </div>

          <div className="space-y-4">
            {data.signals.length === 0 ? (
              <Card>
                <CardContent className="p-8 text-center text-sm text-muted-foreground">
                  No recurring bottlenecks or blocked work clusters detected right now.
                </CardContent>
              </Card>
            ) : (
              data.signals.map((sig) => (
                <Card key={sig.id}>
                  <CardHeader className="pb-2">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <CardTitle className="flex items-center gap-2 text-base">
                        {sig.severity === "High" ? (
                          <AlertTriangle className="h-4 w-4 text-red-600" />
                        ) : (
                          <Activity className="h-4 w-4 text-amber-600" />
                        )}
                        {sig.title}
                      </CardTitle>
                      <div className="flex items-center gap-2">
                        <StatusBadge status={sig.signal_type} />
                        <StatusBadge status={sig.severity} />
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-3 text-xs">
                    <p className="text-sm">{sig.summary}</p>
                    <div className="rounded-lg border border-border bg-muted/40 p-3">
                      <div className="font-semibold text-primary">
                        AI Recommendation (Requires Human Manager Review)
                      </div>
                      <p className="mt-1">{sig.recommended_action}</p>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-muted-foreground">
                      <span>
                        Owner Department: <strong className="text-foreground">{sig.department}</strong> · Reports:{" "}
                        <strong className="text-foreground">{sig.report_count}</strong> · Affected Employees:{" "}
                        <strong className="text-foreground">{sig.affected_employees}</strong>
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {sig.evidence_refs.map((ref) => (
                          <span key={ref} className="rounded bg-muted px-2 py-0.5 font-mono text-[11px]">
                            {ref}
                          </span>
                        ))}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              ))
            )}
          </div>
        </>
      )}
    </div>
  );
}
