"use client";

import React from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  BarChart3,
  BookOpen,
  CalendarDays,
  CheckCircle2,
  ClipboardList,
  GitBranch,
  Home,
  Inbox,
  KeyRound,
  Layers,
  Lock,
  Search,
  ShieldCheck,
  Sparkles,
  Target,
  UserCheck,
  UserPlus,
  Users,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { Button } from "@/components/ui/primitives";

const PROBLEMS_SOLVED = [
  {
    badge: "AI Routing",
    color: "bg-teal-50 text-teal-700 border-teal-200",
    problem: "Employees don't know which department to contact",
    solution: "Plain-language requests are classified into HR, IT, Admin, Finance, Payroll, or L&D with confidence scores.",
  },
  {
    badge: "Work Tasks",
    color: "bg-indigo-50 text-indigo-700 border-indigo-200",
    problem: "Assigned deliverables get lost in email & chat",
    solution: "Structured tasks track progress %, blocker alerts, evidence attachments, and manager approval history.",
  },
  {
    badge: "Approvals",
    color: "bg-amber-50 text-amber-700 border-amber-200",
    problem: "Slow manual approval follow-ups",
    solution: "Multi-step approval chains with SLA deadlines, escalations, and strict anti-self-approval enforcement.",
  },
  {
    badge: "Onboarding",
    color: "bg-emerald-50 text-emerald-700 border-emerald-200",
    problem: "Delayed multi-department new-hire setup",
    solution: "Creating an employee automatically generates Pre-Onboarding, Day 1, and Day 2+ tasks across every team.",
  },
  {
    badge: "Policy RAG",
    color: "bg-cyan-50 text-cyan-700 border-cyan-200",
    problem: "Employees repeatedly ask HR the same policy questions",
    solution: "Knowledge Base searches only approved, published SOPs and returns grounded answers with source citations.",
  },
  {
    badge: "ProblemRadar",
    color: "bg-rose-50 text-rose-700 border-rose-200",
    problem: "Repeated IT/ops bottlenecks go unnoticed",
    solution: "ProblemRadar groups recurring tickets, blocked tasks, and approval delays for human manager investigation.",
  },
];

const MODULES = [
  { title: "Intelligent Tasks", desc: "Assign work, update %, flag blockers, upload files, and review deliverables.", icon: ClipboardList, tone: "bg-teal-50 text-teal-700 border-teal-200" },
  { title: "AI Company Assistant", desc: "Answers policy questions via RAG or classifies & routes requests cleanly.", icon: Sparkles, tone: "bg-indigo-50 text-indigo-700 border-indigo-200" },
  { title: "AI ProblemRadar", desc: "Detects recurring incidents, blocked work patterns, and SLA bottlenecks.", icon: Activity, tone: "bg-rose-50 text-rose-700 border-rose-200" },
  { title: "Role Dashboards", desc: "Tailored views for HR, Dept Managers, Team Leaders, Execs, and Employees.", icon: Layers, tone: "bg-blue-50 text-blue-700 border-blue-200" },
  { title: "7-Tab Employee Profiles", desc: "Overview, Tasks, Requests, Goals, Training, Feedback & Activity History.", icon: Users, tone: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  { title: "Policy Knowledge Base", desc: "Upload PDF, DOCX or Markdown policies with versioning & approval gates.", icon: BookOpen, tone: "bg-cyan-50 text-cyan-700 border-cyan-200" },
  { title: "Onboarding Automation", desc: "Auto-assigns tasks across HR, IT, Admin, Finance, L&D, and Managers.", icon: UserCheck, tone: "bg-amber-50 text-amber-700 border-amber-200" },
  { title: "Approval Workflows", desc: "Configurable multi-step approvals for hardware, software, leave & expenses.", icon: GitBranch, tone: "bg-violet-50 text-violet-700 border-violet-200" },
  { title: "Goals & Performance", desc: "Role-aligned goals, self-assessments, training progress & manager feedback.", icon: Target, tone: "bg-fuchsia-50 text-fuchsia-700 border-fuchsia-200" },
  { title: "Leave & Holiday Calendar", desc: "Working-day calculation, real-time balances, and manager approvals.", icon: CalendarDays, tone: "bg-sky-50 text-sky-700 border-sky-200" },
  { title: "Payroll & DSAR Privacy", desc: "Owner-only synthetic payslips, HR letters & human-reviewed DSAR compliance.", icon: ShieldCheck, tone: "bg-slate-100 text-slate-800 border-slate-300" },
  { title: "Analytics & CSV Exports", desc: "Filterable database charts, department metrics & one-click CSV reports.", icon: BarChart3, tone: "bg-orange-50 text-orange-700 border-orange-200" },
];

const HOW_IT_WORKS = [
  { step: "01", title: "Create Account or Sign In", desc: "Register your employee account in seconds or explore any of the 11 pre-seeded enterprise roles.", pill: "bg-[#0F766E]" },
  { step: "02", title: "Submit Request or Assign Task", desc: "Type requests in plain language or assign structured tasks with deadlines, priorities & subtasks.", pill: "bg-[#0F2038]" },
  { step: "03", title: "AI Classifies & Rules Validate", desc: "AI proposes department, category & approval requirements; backend rules enforce RBAC & human sign-off.", pill: "bg-indigo-600" },
  { step: "04", title: "Track, Unblock & Resolve", desc: "Staff resolve tickets, managers approve work, ProblemRadar flags patterns, and analytics update live.", pill: "bg-emerald-600" },
];

const DEMO_ROLES = [
  { role: "Employee", email: "employee@peopleflow.demo", scope: "My Tasks, AI Requests, Leave, Payslips, DSAR", tag: "bg-teal-100 text-teal-800" },
  { role: "Team Leader", email: "teamlead1@peopleflow.demo", scope: "Team Tasks, Reviews, ProblemRadar, Goals", tag: "bg-indigo-100 text-indigo-800" },
  { role: "Department Manager", email: "manager@peopleflow.demo", scope: "Dept Workload, Approve Work, Approvals", tag: "bg-violet-100 text-violet-800" },
  { role: "HR Admin", email: "hradmin@peopleflow.demo", scope: "Employees, Onboarding, HR Tasks, Policies", tag: "bg-emerald-100 text-emerald-800" },
  { role: "HR Manager", email: "hrmanager@peopleflow.demo", scope: "Publish Policies, DSAR Review, Org Analytics", tag: "bg-cyan-100 text-cyan-800" },
  { role: "IT Staff", email: "itsupport@peopleflow.demo", scope: "IT Tickets, Hardware/Software Tasks", tag: "bg-sky-100 text-sky-800" },
  { role: "Admin Staff", email: "admin@peopleflow.demo", scope: "Facilities, Maintenance & Badge Queues", tag: "bg-amber-100 text-amber-800" },
  { role: "Finance Staff", email: "finance@peopleflow.demo", scope: "Reimbursements, Payroll Queries & Payslips", tag: "bg-orange-100 text-orange-800" },
  { role: "L&D Staff", email: "ldstaff@peopleflow.demo", scope: "Training Modules, Induction & Goals", tag: "bg-fuchsia-100 text-fuchsia-800" },
  { role: "Senior Management", email: "exec@peopleflow.demo", scope: "Executive Bottlenecks, ProblemRadar, CSV", tag: "bg-rose-100 text-rose-800" },
  { role: "Super Admin", email: "superadmin@peopleflow.demo", scope: "Full Governance, Workflows, Integrations, Audit", tag: "bg-slate-900 text-white" },
];

export function PublicLandingPage() {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-[#F8FAFC] text-slate-900">
      {/* Top Navbar */}
      <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-[#0F766E] text-sm font-bold text-white shadow-sm">
              P
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-900">PeopleFlow</div>
              <div className="text-[11px] text-slate-500">Unified Employee Operations</div>
            </div>
          </Link>

          <nav className="hidden items-center gap-6 text-[13px] font-medium text-slate-600 md:flex">
            <a href="#top" className="hover:text-slate-950">Home</a>
            <a href="#why-peopleflow" className="hover:text-slate-950">Why PeopleFlow</a>
            <a href="#modules" className="hover:text-slate-950">Modules</a>
            <a href="#how-it-works" className="hover:text-slate-950">How it works</a>
            <a href="#getting-started" className="hover:text-slate-950">Getting started</a>
            <a href="#roles" className="hover:text-slate-950">Roles</a>
          </nav>

          <div className="flex items-center gap-2.5">
            {user ? (
              <Link href="/">
                <Button size="sm" className="bg-[#0F766E] text-white hover:bg-[#0D665F]">
                  Open Workspace
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
            ) : (
              <>
                <Link href="/login">
                  <Button variant="outline" size="sm" className="border-slate-300 bg-white text-slate-800 hover:bg-slate-50">
                    Sign in
                  </Button>
                </Link>
                <Link href="/login?mode=register">
                  <Button size="sm" className="bg-[#0F766E] text-white hover:bg-[#0D665F]">
                    Get started
                  </Button>
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section id="top" className="border-b border-slate-200 bg-white">
        <div className="mx-auto grid max-w-7xl items-center gap-12 px-4 py-14 sm:px-6 lg:grid-cols-12 lg:py-20">
          {/* Left Hero Copy */}
          <div className="space-y-6 lg:col-span-6">
            <div className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-600">
              <span className="h-2 w-2 rounded-full bg-[#0F766E]" />
              Employee operations platform
            </div>

            <h1 className="text-4xl font-extrabold tracking-tight text-[#0F172A] sm:text-5xl sm:leading-[1.12]">
              Employee requests, routed to the{" "}
              <span className="text-[#0F766E]">right team automatically.</span>
            </h1>

            <p className="max-w-xl text-base leading-relaxed text-slate-600">
              An employee describes a problem in plain language — a broken laptop, a leave request, a payslip query.
              PeopleFlow classifies it, applies your approval rules, assigns it to HR, IT, Admin, Finance or L&amp;D,
              and tracks work tasks to resolution.
            </p>

            <div className="flex flex-wrap gap-3">
              <Link href="/login?mode=register">
                <Button size="lg" className="bg-[#0F766E] px-6 text-white hover:bg-[#0D665F]">
                  Create account
                </Button>
              </Link>
              <Link href="/login">
                <Button size="lg" variant="outline" className="border-slate-300 bg-white px-6 text-slate-800 hover:bg-slate-50">
                  View the live demo
                </Button>
              </Link>
            </div>

            <p className="text-xs text-slate-500">
              Demo workspace with 11 role accounts — password{" "}
              <code className="rounded bg-slate-100 px-1.5 py-0.5 font-mono font-semibold text-slate-800">
                Password123!
              </code>
              . Create your own Employee account or sign into any role instantly.
            </p>
          </div>

          {/* Right Live App Preview Frame (matching Screenshot 1) */}
          <div className="lg:col-span-6">
            <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xl">
              <div className="grid sm:grid-cols-12">
                {/* Mini Dark Navy Sidebar */}
                <div className="bg-[#0F2038] p-4 text-slate-300 sm:col-span-4">
                  <div className="flex items-center gap-2 pb-4">
                    <div className="flex h-6 w-6 items-center justify-center rounded-md bg-[#0F766E] text-[11px] font-bold text-white">
                      P
                    </div>
                    <span className="text-xs font-bold text-white">PeopleFlow</span>
                  </div>

                  <div className="space-y-1 text-[11px]">
                    <div className="flex items-center gap-2 rounded-md bg-white/10 px-2.5 py-1.5 font-semibold text-white">
                      <Home className="h-3.5 w-3.5" />
                      Home
                    </div>
                    <div className="flex items-center justify-between px-2.5 py-1.5">
                      <span className="flex items-center gap-2"><ClipboardList className="h-3.5 w-3.5" /> Tasks</span>
                      <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px]">5</span>
                    </div>
                    <div className="flex items-center justify-between px-2.5 py-1.5">
                      <span className="flex items-center gap-2"><Inbox className="h-3.5 w-3.5" /> Tickets</span>
                      <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px]">4</span>
                    </div>
                    <div className="flex items-center justify-between px-2.5 py-1.5">
                      <span className="flex items-center gap-2"><CheckCircle2 className="h-3.5 w-3.5" /> Approvals</span>
                      <span className="rounded bg-white/10 px-1.5 py-0.5 text-[10px]">3</span>
                    </div>

                    <div className="pt-3 pb-1 text-[9px] font-bold uppercase tracking-wider text-slate-500">People</div>
                    <div className="flex items-center gap-2 px-2.5 py-1"><Users className="h-3.5 w-3.5" /> Employees</div>
                    <div className="flex items-center gap-2 px-2.5 py-1"><UserCheck className="h-3.5 w-3.5" /> Onboarding</div>
                    <div className="flex items-center gap-2 px-2.5 py-1"><CalendarDays className="h-3.5 w-3.5" /> Leave &amp; Payroll</div>

                    <div className="pt-3 pb-1 text-[9px] font-bold uppercase tracking-wider text-slate-500">Insights</div>
                    <div className="flex items-center gap-2 px-2.5 py-1"><Activity className="h-3.5 w-3.5" /> ProblemRadar</div>
                  </div>
                </div>

                {/* Mini Workspace Canvas */}
                <div className="bg-[#F8FAFC] p-4 sm:col-span-8 space-y-3">
                  <div className="flex items-center justify-between gap-2 border-b border-slate-200 pb-2.5">
                    <span className="text-xs font-bold text-slate-800">Home</span>
                    <div className="flex items-center gap-1.5 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[10px] text-slate-400">
                      <Search className="h-3 w-3" />
                      Search tickets, people, policies
                    </div>
                    <span className="rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-semibold text-teal-800 border border-teal-200">
                      Employee
                    </span>
                  </div>

                  <div className="rounded-xl border border-slate-200 bg-white p-3 text-xs shadow-sm space-y-2">
                    <p className="font-medium text-slate-800">
                      &ldquo;I need a replacement laptop — my screen is cracked.&rdquo;
                    </p>
                    <div className="flex flex-wrap items-center gap-1.5 text-[10px]">
                      <span className="rounded bg-teal-50 px-2 py-0.5 font-semibold text-teal-800 border border-teal-200">
                        IT · Hardware
                      </span>
                      <span className="text-slate-400">→</span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                        Manager approval
                      </span>
                      <span className="text-slate-400">→</span>
                      <span className="rounded bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700 border border-emerald-200">
                        Ticket created · 94% confidence
                      </span>
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-2">
                    <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                      <div className="text-base font-bold text-slate-900">7</div>
                      <div className="text-[10px] text-slate-500">Open requests</div>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                      <div className="text-base font-bold text-slate-900">3</div>
                      <div className="text-[10px] text-slate-500">Pending approvals</div>
                    </div>
                    <div className="rounded-xl border border-slate-200 bg-white p-2.5">
                      <div className="text-base font-bold text-amber-600">1</div>
                      <div className="text-[10px] text-slate-500">Overdue (SLA)</div>
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-2 text-[11px]">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-[#0F766E]">PF-104</span>
                        <span className="font-medium text-slate-800">Replacement laptop — cracked screen</span>
                      </div>
                      <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-700 border border-amber-200">
                        Pending approval
                      </span>
                    </div>
                    <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-3 py-2 text-[11px]">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-[#0F766E]">PF-103</span>
                        <span className="font-medium text-slate-800">SSO login fails on company email</span>
                      </div>
                      <span className="rounded-full bg-teal-50 px-2 py-0.5 text-[10px] font-medium text-teal-700 border border-teal-200">
                        IT Assigned
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Why PeopleFlow */}
      <section id="why-peopleflow" className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="max-w-2xl">
          <span className="text-xs font-bold uppercase tracking-wider text-[#0F766E]">Why PeopleFlow</span>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-[#0F172A] sm:text-3xl">
            Built to eliminate operational friction across every department
          </h2>
        </div>

        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {PROBLEMS_SOLVED.map((item) => (
            <div key={item.problem} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm transition-shadow hover:shadow-md">
              <span className={`inline-flex rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${item.color}`}>
                {item.badge}
              </span>
              <h3 className="mt-3 text-sm font-bold text-slate-900">{item.problem}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{item.solution}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Modules */}
      <section id="modules" className="border-y border-slate-200 bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-wider text-[#0F766E]">Modules</span>
              <h2 className="mt-1 text-2xl font-bold tracking-tight text-[#0F172A] sm:text-3xl">
                12 Integrated Operations Modules Connected to One Database
              </h2>
            </div>
            <Link href="/login">
              <Button variant="outline" size="sm">Open Live Workspace <ArrowRight className="h-3.5 w-3.5" /></Button>
            </Link>
          </div>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {MODULES.map((mod) => {
              const Icon = mod.icon;
              return (
                <div key={mod.title} className="flex items-start gap-3.5 rounded-2xl border border-slate-200 bg-[#F8FAFC] p-4">
                  <div className={`shrink-0 rounded-xl border p-2.5 ${mod.tone}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">{mod.title}</h3>
                    <p className="mt-1 text-xs leading-relaxed text-slate-600">{mod.desc}</p>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-16 sm:px-6">
        <div className="max-w-2xl">
          <span className="text-xs font-bold uppercase tracking-wider text-[#0F766E]">How It Works</span>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-[#0F172A] sm:text-3xl">
            From intake to complete resolution in 4 transparent steps
          </h2>
        </div>

        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {HOW_IT_WORKS.map((s) => (
            <div key={s.step} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className={`inline-flex h-8 w-8 items-center justify-center rounded-lg ${s.pill} text-xs font-bold text-white`}>
                {s.step}
              </div>
              <h3 className="mt-4 text-sm font-bold text-slate-900">{s.title}</h3>
              <p className="mt-1.5 text-xs leading-relaxed text-slate-600">{s.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Getting Started & Roles */}
      <section id="getting-started" className="border-t border-slate-200 bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="grid gap-8 lg:grid-cols-12">
            <div className="rounded-2xl border border-slate-200 bg-[#0F2038] p-6 text-white lg:col-span-5">
              <div className="inline-flex items-center gap-2 rounded-full bg-[#0F766E]/30 px-3 py-1 text-xs font-semibold text-teal-300 border border-teal-500/30">
                <UserPlus className="h-3.5 w-3.5" />
                Create your account
              </div>
              <h2 className="mt-4 text-2xl font-bold">Start using PeopleFlow in 30 seconds</h2>
              <ol className="mt-5 space-y-4 text-xs text-slate-300">
                <li className="flex gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#0F766E] font-bold text-white">1</span>
                  <div>
                    <strong className="text-sm text-white">Open Create Account</strong>
                    <p className="mt-0.5">Enter your Full Name, Work Email, Department, and a password (minimum 6 characters).</p>
                  </div>
                </li>
                <li className="flex gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#0F766E] font-bold text-white">2</span>
                  <div>
                    <strong className="text-sm text-white">Instant Workspace Provisioning</strong>
                    <p className="mt-0.5">You are signed in immediately, added to the Employee Directory, and linked to your Department Manager.</p>
                  </div>
                </li>
                <li className="flex gap-3">
                  <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#0F766E] font-bold text-white">3</span>
                  <div>
                    <strong className="text-sm text-white">Explore Requests, Tasks &amp; Policies</strong>
                    <p className="mt-0.5">Submit natural-language requests, update tasks, check leave balances, or switch into any of the 11 demo roles.</p>
                  </div>
                </li>
              </ol>
              <div className="mt-6 flex flex-wrap gap-3">
                <Link href="/login?mode=register" className="flex-1">
                  <Button className="w-full bg-[#0F766E] text-white hover:bg-[#0D665F]">Create account</Button>
                </Link>
                <Link href="/login" className="flex-1">
                  <Button variant="outline" className="w-full border-white/25 bg-white/10 text-white hover:bg-white/20">
                    Sign in
                  </Button>
                </Link>
              </div>
            </div>

            <div id="roles" className="rounded-2xl border border-slate-200 bg-[#F8FAFC] p-6 lg:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#0F766E]">
                  <KeyRound className="h-4 w-4" />
                  11 Enterprise Role Accounts (Password: Password123!)
                </div>
                <span className="text-xs text-slate-500">Click any role to sign in</span>
              </div>
              <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
                {DEMO_ROLES.map((item) => (
                  <Link
                    key={item.email}
                    href={`/login?email=${encodeURIComponent(item.email)}`}
                    className="flex items-start justify-between gap-2 rounded-xl border border-slate-200 bg-white p-3 text-xs transition-colors hover:border-[#0F766E]"
                  >
                    <div className="min-w-0">
                      <span className={`inline-block rounded-full px-2 py-0.5 text-[10px] font-bold ${item.tag}`}>
                        {item.role}
                      </span>
                      <div className="mt-1 truncate font-mono text-[11px] text-slate-700">{item.email}</div>
                      <div className="mt-0.5 truncate text-[11px] text-slate-500">{item.scope}</div>
                    </div>
                    <ArrowRight className="mt-1 h-3.5 w-3.5 shrink-0 text-slate-400" />
                  </Link>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-[#0F2038] py-7 text-slate-300">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 text-xs sm:px-6">
          <div className="flex items-center gap-2">
            <Lock className="h-4 w-4 text-teal-400" />
            <span>Bcrypt Password Hashing · JWT Authentication · Server-Side RBAC · Immutable Audit Trail</span>
          </div>
          <span className="text-slate-400">PeopleFlow — Unified Employee Operations Platform</span>
        </div>
      </footer>
    </div>
  );
}
