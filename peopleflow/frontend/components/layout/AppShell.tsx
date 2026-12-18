"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  ArrowLeftRight,
  BarChart3,
  Bell,
  BookOpen,
  CalendarDays,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Home,
  Inbox,
  LogOut,
  Menu,
  Moon,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Target,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { cn } from "@/lib/utils";
import { Input } from "@/components/ui/primitives";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  requiredAny?: string[];
  badge?: number;
}

interface NavSection {
  title: string;
  items: NavItem[];
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, hasPermission, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [unreadCount, setUnreadCount] = useState(0);
  const [taskCount, setTaskCount] = useState(0);
  const [ticketCount, setTicketCount] = useState(0);
  const [approvalCount, setApprovalCount] = useState(0);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [globalQuery, setGlobalQuery] = useState("");
  const [dark, setDark] = useState(false);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("peopleflow_theme") : null;
    if (saved === "dark") {
      setDark(true);
      document.documentElement.classList.add("dark");
    }
  }, []);

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("peopleflow_theme", next ? "dark" : "light");
  };

  useEffect(() => {
    if (!loading && !user && pathname !== "/login" && pathname !== "/" && pathname !== "/welcome") {
      router.replace("/login");
    }
  }, [loading, user, pathname, router]);

  useEffect(() => {
    if (!user) return;
    apiRequest<{ unread_count: number }>("/notifications/unread-count")
      .then((res) => setUnreadCount(res.unread_count))
      .catch(() => {});
    apiRequest<{ id: number }[]>("/tasks")
      .then((res) => setTaskCount(res.length))
      .catch(() => {});
    apiRequest<{ id: number }[]>("/tickets")
      .then((res) => setTicketCount(res.length))
      .catch(() => {});
    if (hasPermission("approvals:read_assigned")) {
      apiRequest<{ id: number }[]>("/approvals?status=Pending")
        .then((res) => setApprovalCount(res.length))
        .catch(() => {});
    }
  }, [user, pathname, hasPermission]);

  if (pathname === "/login" || pathname === "/welcome") {
    return <>{children}</>;
  }

  if (!loading && !user && pathname === "/") {
    return <>{children}</>;
  }

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-sm text-muted-foreground">
        Loading PeopleFlow workspace...
      </div>
    );
  }

  const sections: NavSection[] = [
    {
      title: "WORKSPACE",
      items: [
        { label: "Home", href: "/", icon: Home },
        { label: "Tasks", href: "/tasks", icon: ClipboardList, badge: taskCount },
        {
          label: "Tickets",
          href: hasPermission("tickets:read_department") || hasPermission("tickets:read_all") ? "/tickets" : "/requests",
          icon: Inbox,
          badge: ticketCount,
        },
        { label: "Policies", href: "/policies", icon: BookOpen },
        {
          label: "Approvals",
          href: "/approvals",
          icon: CheckSquare,
          requiredAny: ["approvals:read_assigned", "leave:approve"],
          badge: approvalCount,
        },
      ],
    },
    {
      title: "PEOPLE",
      items: [
        { label: "Employees", href: "/employees", icon: Users, requiredAny: ["employees:read_directory"] },
        { label: "Onboarding", href: "/onboarding", icon: UserCheck },
        { label: "Leave & Payroll", href: "/leave", icon: CalendarDays },
        { label: "Goals & Performance", href: "/goals", icon: Target },
        { label: "Payroll & Docs", href: "/documents", icon: Inbox },
      ],
    },
    {
      title: "INSIGHTS",
      items: [
        { label: "ProblemRadar", href: "/problem-radar", icon: Activity, requiredAny: ["problem_radar:read"] },
        {
          label: "Analytics",
          href: "/analytics",
          icon: BarChart3,
          requiredAny: ["analytics:read_department", "analytics:read_all", "hr_dashboard:read"],
        },
        { label: "Notifications", href: "/notifications", icon: Bell, badge: unreadCount },
      ],
    },
    {
      title: "TOOLS & GOVERNANCE",
      items: [
        { label: "AI Assistant", href: "/assistant", icon: Sparkles },
        { label: "DSAR Privacy", href: "/dsar", icon: ShieldCheck },
        { label: "Settings", href: "/settings", icon: Settings },
        { label: "Platform Guide", href: "/welcome", icon: BookOpen },
      ],
    },
  ];

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const q = globalQuery.trim();
    if (!q) return;
    router.push(`/tasks?search=${encodeURIComponent(q)}`);
  };

  const initials = user.full_name
    .split(" ")
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-[#0F2038] p-3 text-slate-300">
      <div className="min-h-0 flex-1 overflow-y-auto pr-0.5">
        <div className="mb-5 flex items-center justify-between px-2 pt-1">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#0F766E] text-sm font-bold text-white">
              P
            </div>
            {!collapsed && (
              <div>
                <div className="text-sm font-bold tracking-tight text-white">PeopleFlow</div>
                <div className="text-[11px] text-slate-400">Employee Operations</div>
              </div>
            )}
          </Link>
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="hidden rounded-md p-1 text-slate-400 hover:bg-white/10 hover:text-white lg:block"
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
          <button
            onClick={() => setMobileOpen(false)}
            className="rounded-md p-1 text-slate-400 hover:bg-white/10 lg:hidden"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-4">
          {sections.map((section) => {
            const visibleItems = section.items.filter(
              (item) => !item.requiredAny || item.requiredAny.some((p) => hasPermission(p))
            );
            if (visibleItems.length === 0) return null;
            return (
              <div key={section.title}>
                {!collapsed && (
                  <div className="px-2.5 pb-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-500">
                    {section.title}
                  </div>
                )}
                <nav className="space-y-0.5">
                  {visibleItems.map((item) => {
                    const Icon = item.icon;
                    const active = pathname === item.href || (item.href !== "/" && pathname.startsWith(item.href));
                    return (
                      <Link
                        key={item.href + item.label}
                        href={item.href}
                        onClick={() => setMobileOpen(false)}
                        title={collapsed ? item.label : undefined}
                        className={cn(
                          "flex items-center justify-between rounded-lg px-2.5 py-2 text-[13px] font-medium transition-colors",
                          active
                            ? "bg-white/12 text-white shadow-sm"
                            : "text-slate-300 hover:bg-white/5 hover:text-white"
                        )}
                      >
                        <span className="flex items-center gap-2.5 truncate">
                          <Icon className="h-4 w-4 shrink-0" />
                          {!collapsed && <span className="truncate">{item.label}</span>}
                        </span>
                        {!collapsed && item.badge && item.badge > 0 ? (
                          <span className="rounded-full bg-white/10 px-2 py-0.5 text-[10px] font-semibold text-slate-200">
                            {item.badge}
                          </span>
                        ) : null}
                      </Link>
                    );
                  })}
                </nav>
              </div>
            );
          })}
        </div>
      </div>

      <div className="border-t border-white/10 pt-3">
        <button
          type="button"
          onClick={async () => {
            await logout();
            router.push("/login");
          }}
          className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-300 hover:bg-white/10 hover:text-white"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {!collapsed && <span>Sign out ({user.full_name.split(" ")[0]})</span>}
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-background">
      <aside className={cn("hidden shrink-0 transition-all lg:block", collapsed ? "w-16" : "w-60")}>
        {sidebarContent}
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <aside className="relative z-10 w-64 shadow-xl">{sidebarContent}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center justify-between gap-4 border-b border-border bg-card px-4 lg:px-6">
          <div className="flex flex-1 items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="rounded-md p-1.5 text-muted-foreground hover:bg-muted lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>

            <form onSubmit={handleGlobalSearch} className="max-w-md flex-1">
              <div className="relative">
                <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-muted-foreground" />
                <Input
                  value={globalQuery}
                  onChange={(e) => setGlobalQuery(e.target.value)}
                  placeholder="Search tickets, people, policies... (try: laptop)"
                  className="h-9 bg-muted/40 pl-9 text-xs"
                />
              </div>
            </form>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="hidden items-center gap-1.5 rounded-full border border-border bg-muted/40 px-3 py-1 text-xs font-medium text-foreground sm:flex">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              Demo workspace
            </div>

            <button
              type="button"
              onClick={toggleTheme}
              className="rounded-lg border border-border p-2 text-muted-foreground hover:bg-muted hover:text-foreground"
              title="Toggle light/dark theme"
            >
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            <Link
              href="/notifications"
              className="relative rounded-lg border border-border p-2 text-muted-foreground hover:bg-muted hover:text-foreground"
              title="Notifications"
            >
              <Bell className="h-4 w-4" />
              {unreadCount > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white">
                  {unreadCount}
                </span>
              )}
            </Link>

            <Link
              href="/login"
              className="rounded-lg border border-border p-2 text-muted-foreground hover:bg-muted hover:text-foreground"
              title="Switch demo role / account"
            >
              <ArrowLeftRight className="h-4 w-4" />
            </Link>

            <Link
              href="/profile"
              className="flex h-8 w-8 items-center justify-center rounded-full bg-[#0F766E] text-xs font-bold text-white shadow-sm"
              title={`${user.full_name} (${user.role.name})`}
            >
              {initials}
            </Link>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 lg:p-6">{children}</main>
      </div>
    </div>
  );
}
