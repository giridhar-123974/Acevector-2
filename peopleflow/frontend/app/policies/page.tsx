"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { BookOpen, CheckCircle2, FileUp, Search, Sparkles } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDate } from "@/lib/utils";
import type { Policy, PolicyAskResponse } from "@/types";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  StatusBadge,
  Textarea,
} from "@/components/ui/primitives";

export default function PoliciesPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("policies:manage");
  const canPublish = hasPermission("policies:publish");

  const [question, setQuestion] = useState("");
  const [answerRes, setAnswerRes] = useState<PolicyAskResponse | null>(null);
  const [asking, setAsking] = useState(false);
  const [policies, setPolicies] = useState<Policy[]>([]);

  // HR upload state
  const [showUpload, setShowUpload] = useState(false);
  const [code, setCode] = useState("");
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("Leave Policy");
  const [file, setFile] = useState<File | null>(null);
  const [textBody, setTextBody] = useState("");
  const [publishNow, setPublishNow] = useState(false);
  const [uploadMsg, setUploadMsg] = useState<string | null>(null);

  const loadPolicies = async () => {
    const data = await apiRequest<Policy[]>(`/policies?include_drafts=${canManage}`);
    setPolicies(data);
  };

  useEffect(() => {
    loadPolicies();
  }, [canManage]);

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    try {
      const res = await apiRequest<PolicyAskResponse>("/policies/ask", {
        method: "POST",
        body: JSON.stringify({ question: question.trim() }),
      });
      setAnswerRes(res);
    } finally {
      setAsking(false);
    }
  };

  const handleUploadPolicy = async (e: React.FormEvent) => {
    e.preventDefault();
    setUploadMsg(null);
    if (file) {
      const form = new FormData();
      form.append("code", code);
      form.append("title", title);
      form.append("category", category);
      form.append("publish_immediately", String(publishNow && canPublish));
      form.append("file", file);
      await apiRequest<Policy>("/policies/upload", { method: "POST", body: form });
    } else {
      await apiRequest<Policy>("/policies/text", {
        method: "POST",
        body: JSON.stringify({
          code,
          title,
          category,
          content_text: textBody,
          publish_immediately: publishNow && canPublish,
        }),
      });
    }
    setUploadMsg("Policy version indexed and saved.");
    setCode("");
    setTitle("");
    setTextBody("");
    setFile(null);
    await loadPolicies();
  };

  const handlePublishVersion = async (versionId: number) => {
    await apiRequest(`/policies/versions/${versionId}/publish`, { method: "POST" });
    await loadPolicies();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Company Policy Knowledge Base</h1>
          <p className="text-sm text-muted-foreground">
            Grounded answers strictly from approved, published company policies and SOPs.
          </p>
        </div>
        {canManage && (
          <Button variant="outline" onClick={() => setShowUpload(!showUpload)}>
            <FileUp className="h-4 w-4" />
            {showUpload ? "Close Upload" : "Upload Policy"}
          </Button>
        )}
      </div>

      {/* RAG Policy Assistant */}
      <Card className="border-primary/20">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-primary" />
            Ask About Company Policies
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <form onSubmit={handleAsk} className="flex flex-col gap-2 sm:flex-row">
            <Input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder='e.g. "How many annual leaves can I take?" or "What is the WFH policy?"'
            />
            <Button type="submit" disabled={asking || question.trim().length < 3}>
              <Search className="h-4 w-4" />
              {asking ? "Searching..." : "Ask Policy AI"}
            </Button>
          </form>

          {answerRes && (
            <div className="space-y-3 rounded-xl border border-border bg-muted/40 p-4 text-sm">
              <div className="whitespace-pre-line leading-relaxed">{answerRes.answer}</div>
              {answerRes.citations.length > 0 && (
                <div className="space-y-2 border-t border-border pt-3">
                  <div className="text-xs font-semibold text-muted-foreground">
                    Verified Sources ({answerRes.citations.length})
                  </div>
                  <div className="grid gap-2 md:grid-cols-2">
                    {answerRes.citations.map((c, idx) => (
                      <div key={idx} className="rounded-lg border border-border bg-card p-3 text-xs">
                        <div className="font-semibold text-primary">
                          {c.policy_title} (v{c.version_number})
                        </div>
                        <div className="text-[11px] text-muted-foreground">Section: {c.section_title}</div>
                        <p className="mt-1 line-clamp-3 text-muted-foreground">{c.excerpt}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              <div className="flex flex-wrap gap-2 pt-1">
                {answerRes.suggested_action && (
                  <Link href={answerRes.suggested_action.route}>
                    <Button size="sm">{answerRes.suggested_action.label}</Button>
                  </Link>
                )}
                {answerRes.suggest_create_request && (
                  <Link href="/requests/new">
                    <Button size="sm" variant="outline">
                      Ask HR via Smart Request
                    </Button>
                  </Link>
                )}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* HR Upload Form */}
      {canManage && showUpload && (
        <Card>
          <CardHeader>
            <CardTitle>Upload Policy Document (PDF, DOCX, Markdown, or Text)</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleUploadPolicy} className="space-y-3 text-sm">
              {uploadMsg && (
                <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs text-emerald-700">
                  {uploadMsg}
                </div>
              )}
              <div className="grid gap-3 sm:grid-cols-3">
                <Input required placeholder="Policy Code (e.g. POL-IT-02)" value={code} onChange={(e) => setCode(e.target.value)} />
                <Input required placeholder="Policy Title" value={title} onChange={(e) => setTitle(e.target.value)} />
                <Input required placeholder="Category" value={category} onChange={(e) => setCategory(e.target.value)} />
              </div>
              <div className="space-y-1">
                <label className="text-xs font-medium">Upload PDF/DOCX/MD/TXT File (optional if pasting text)</label>
                <Input type="file" accept=".pdf,.docx,.md,.txt" onChange={(e) => setFile(e.target.files?.[0] || null)} />
              </div>
              {!file && (
                <Textarea
                  placeholder="Or paste policy markdown/text here..."
                  value={textBody}
                  onChange={(e) => setTextBody(e.target.value)}
                />
              )}
              {canPublish && (
                <label className="flex items-center gap-2 text-xs">
                  <input type="checkbox" checked={publishNow} onChange={(e) => setPublishNow(e.target.checked)} />
                  Approve and publish immediately for employee RAG search
                </label>
              )}
              <Button type="submit">Save & Index Policy Version</Button>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Policy Library */}
      <div className="grid gap-4 md:grid-cols-2">
        {policies.map((pol) => (
          <Card key={pol.id}>
            <CardHeader>
              <div className="flex items-start justify-between gap-2">
                <div>
                  <CardTitle className="flex items-center gap-2">
                    <BookOpen className="h-4 w-4 text-primary" />
                    {pol.title}
                  </CardTitle>
                  <p className="mt-1 text-xs text-muted-foreground">
                    {pol.code} · {pol.category} · Owner: {pol.department_owner}
                  </p>
                </div>
              </div>
            </CardHeader>
            <CardContent className="space-y-2">
              {pol.versions.map((ver) => (
                <div key={ver.id} className="rounded-lg border border-border p-3 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold">
                      Version {ver.version_number} ({ver.file_type.toUpperCase()})
                    </span>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={ver.is_published ? "Approved" : ver.approval_status} />
                      {canPublish && !ver.is_published && (
                        <Button size="sm" variant="outline" onClick={() => handlePublishVersion(ver.id)}>
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          Publish
                        </Button>
                      )}
                    </div>
                  </div>
                  <p className="mt-1.5 line-clamp-3 text-muted-foreground">{ver.extracted_text}</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">
                    Updated {formatDate(ver.published_at || ver.created_at)}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
        ))}
      </div>
    </div>
  );
}
