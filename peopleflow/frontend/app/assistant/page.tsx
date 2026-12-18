"use client";

import React, { useState } from "react";
import Link from "next/link";
import { BookOpen, CheckCircle2, Send, Sparkles } from "lucide-react";
import { apiRequest } from "@/services/api";
import { Button, Card, CardContent, CardHeader, CardTitle, Input, StatusBadge } from "@/components/ui/primitives";

interface AssistantMessage {
  role: "user" | "assistant";
  text: string;
  classification?: {
    department: string;
    category: string;
    priority: string;
    requires_approval: boolean;
    reason: string;
    confidence: number;
  } | null;
  policyCitations?: { policy_title: string; version_number: number; section_title: string; excerpt: string }[];
  canConfirmRequest?: boolean;
  sourcePrompt?: string;
  createdTicketNumber?: string | null;
}

const SAMPLE_PROMPTS = [
  "I need a laptop for my new project.",
  "I cannot access my company email.",
  "What is the leave policy?",
  "I need reimbursement for my client travel hotel bill.",
  "I want to apply for leave next week.",
  "I need an employment verification letter.",
];

export default function AiAssistantPage() {
  const [input, setInput] = useState("");
  const [messages, setMessages] = useState<AssistantMessage[]>([
    {
      role: "assistant",
      text: "Hello! I am the PeopleFlow AI Company Assistant. Ask me about company policies or describe any HR, IT, Finance, Admin, or L&D request.",
    },
  ]);
  const [sending, setSending] = useState(false);

  const sendPrompt = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setInput("");
    setSending(true);
    try {
      const res = await apiRequest<{
        mode: string;
        reply: string;
        needs_more_info: boolean;
        classification: AssistantMessage["classification"];
        policy_answer?: { citations: AssistantMessage["policyCitations"] } | null;
      }>("/ai/assistant", {
        method: "POST",
        body: JSON.stringify({ message: trimmed, auto_create_request: false }),
      });

      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.reply,
          classification: res.classification,
          policyCitations: res.policy_answer?.citations || [],
          canConfirmRequest: res.mode === "request_ready",
          sourcePrompt: trimmed,
        },
      ]);
    } finally {
      setSending(false);
    }
  };

  const confirmCreate = async (idx: number, promptText: string) => {
    const created = await apiRequest<{ ticket?: { ticket_number: string }; department_name?: string; status: string }>(
      "/requests",
      {
        method: "POST",
        body: JSON.stringify({ message: promptText }),
      }
    );
    setMessages((prev) =>
      prev.map((m, i) =>
        i === idx
          ? {
              ...m,
              canConfirmRequest: false,
              createdTicketNumber: created.ticket?.ticket_number || "Created",
            }
          : m
      )
    );
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">AI Company Assistant</h1>
        <p className="text-sm text-muted-foreground">
          One conversational entry point for policy Q&A (RAG) and validated department request routing.
        </p>
      </div>

      <div className="flex flex-wrap gap-2">
        {SAMPLE_PROMPTS.map((p) => (
          <button
            key={p}
            type="button"
            onClick={() => sendPrompt(p)}
            className="rounded-full border border-border bg-card px-3 py-1.5 text-xs hover:border-primary/40 hover:bg-muted"
          >
            {p}
          </button>
        ))}
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <Sparkles className="h-4 w-4 text-indigo-600" />
            Conversation
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="max-h-[460px] space-y-3 overflow-y-auto pr-1">
            {messages.map((m, idx) => (
              <div
                key={idx}
                className={`rounded-xl p-3.5 text-sm ${
                  m.role === "user"
                    ? "ml-auto max-w-xl bg-primary text-primary-foreground"
                    : "max-w-2xl border border-border bg-muted/40"
                }`}
              >
                <div className="whitespace-pre-line">{m.text}</div>

                {m.classification && (
                  <div className="mt-2.5 rounded-lg border border-border bg-card p-3 text-xs text-foreground space-y-1.5">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={m.classification.department} />
                      <span className="font-semibold">{m.classification.category}</span>
                      <StatusBadge status={m.classification.priority} />
                      <span className="text-muted-foreground">
                        {m.classification.requires_approval ? "Approval Required" : "Direct Routing"} ·{" "}
                        {Math.round(m.classification.confidence * 100)}%
                      </span>
                    </div>
                    <p className="text-muted-foreground">{m.classification.reason}</p>
                    {m.canConfirmRequest && m.sourcePrompt && (
                      <Button size="sm" onClick={() => confirmCreate(idx, m.sourcePrompt!)}>
                        Confirm & Submit Request
                      </Button>
                    )}
                    {m.createdTicketNumber && (
                      <div className="flex items-center gap-2 text-emerald-600 font-semibold">
                        <CheckCircle2 className="h-4 w-4" />
                        Ticket {m.createdTicketNumber} created!{" "}
                        <Link href="/requests" className="underline">
                          Track Request
                        </Link>
                      </div>
                    )}
                  </div>
                )}

                {m.policyCitations && m.policyCitations.length > 0 && (
                  <div className="mt-2.5 space-y-1.5 text-xs">
                    {m.policyCitations.slice(0, 2).map((c, cIdx) => (
                      <div key={cIdx} className="rounded-lg border border-border bg-card p-2.5">
                        <div className="flex items-center gap-1.5 font-semibold text-primary">
                          <BookOpen className="h-3.5 w-3.5" />
                          {c.policy_title} (v{c.version_number}) — {c.section_title}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              sendPrompt(input);
            }}
            className="flex gap-2 border-t border-border pt-3"
          >
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask a policy question or describe a request..."
              disabled={sending}
            />
            <Button type="submit" disabled={sending || input.trim().length < 2}>
              <Send className="h-4 w-4" />
              Send
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
