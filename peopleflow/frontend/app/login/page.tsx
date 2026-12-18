"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Send,
  Shield,
  UserPlus,
  Users,
} from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import type { Department } from "@/types";
import { Button, Input, Select } from "@/components/ui/primitives";

const DEMO_ACCOUNTS = [
  { role: "Employee", email: "employee@peopleflow.demo", name: "Aarav Sharma" },
  { role: "Team Leader", email: "teamlead1@peopleflow.demo", name: "Arjun Verma" },
  { role: "Dept Manager (IT)", email: "manager@peopleflow.demo", name: "Rohan Kulkarni" },
  { role: "Dept Manager (Ops)", email: "opsmanager@peopleflow.demo", name: "Nandini Deshmukh" },
  { role: "HR Admin", email: "hradmin@peopleflow.demo", name: "Priya Nair" },
  { role: "HR Manager", email: "hrmanager@peopleflow.demo", name: "Vikram Mehta" },
  { role: "IT Staff", email: "itsupport@peopleflow.demo", name: "Karthik S." },
  { role: "Admin Staff", email: "admin@peopleflow.demo", name: "Meera Joshi" },
  { role: "Finance Staff", email: "finance@peopleflow.demo", name: "Siddharth Verma" },
  { role: "L&D Staff", email: "ldstaff@peopleflow.demo", name: "Kavya Krishnan" },
  { role: "Senior Management", email: "exec@peopleflow.demo", name: "Rajeshwar Iyer" },
  { role: "Super Admin", email: "superadmin@peopleflow.demo", name: "Ananya Rao" },
];

export default function LoginAndRegisterPage() {
  const { login, register } = useAuth();
  const router = useRouter();

  const [mode, setMode] = useState<"login" | "register">("login");

  // Sign In state
  const [email, setEmail] = useState("employee@peopleflow.demo");
  const [password, setPassword] = useState("Password123!");

  // Create Account state
  const [departments, setDepartments] = useState<Department[]>([]);
  const [regName, setRegName] = useState("");
  const [regEmail, setRegEmail] = useState("");
  const [regDeptId, setRegDeptId] = useState("");
  const [regDesignation, setRegDesignation] = useState("Associate");
  const [regPassword, setRegPassword] = useState("");

  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const sp = new URLSearchParams(window.location.search);
      if (sp.get("mode") === "register") setMode("register");
      const presetEmail = sp.get("email");
      if (presetEmail) {
        setMode("login");
        setEmail(presetEmail);
      }
    }
    apiRequest<Department[]>("/auth/public-departments")
      .then((depts) => {
        setDepartments(depts);
        if (depts.length > 0) setRegDeptId(String(depts[0].id));
      })
      .catch(() => {});
  }, []);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const loggedInUser = await login(email, password);
      if (typeof window !== "undefined") {
        sessionStorage.setItem(
          "peopleflow_welcome_toast",
          `Welcome, ${loggedInUser.full_name}! Signed in as ${loggedInUser.role.name}`
        );
      }
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed");
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (regPassword.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    setSubmitting(true);
    try {
      const newUser = await register({
        full_name: regName.trim(),
        email: regEmail.trim(),
        password: regPassword,
        department_id: regDeptId ? Number(regDeptId) : undefined,
        designation: regDesignation.trim() || "Associate",
        location: "Bengaluru HQ",
      });
      if (typeof window !== "undefined") {
        sessionStorage.setItem(
          "peopleflow_welcome_toast",
          `Welcome, ${newUser.full_name}! Signed in as ${newUser.role.name}`
        );
      }
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Account creation failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      {/* Left Brand Navy Panel (matching Screenshot 2) */}
      <div className="flex flex-col justify-between bg-[#0B1B32] p-8 text-white sm:p-12 lg:p-14">
        <div className="space-y-10">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#0F766E] text-base font-bold text-white">
              P
            </div>
            <div>
              <div className="text-lg font-bold tracking-tight">PeopleFlow</div>
              <div className="text-xs text-slate-400">Unified Employee Operations Platform</div>
            </div>
          </div>

          <div className="space-y-4">
            <h1 className="text-3xl font-extrabold tracking-tight sm:text-4xl sm:leading-tight">
              Every employee request, <span className="text-teal-400">in one place.</span>
            </h1>
            <p className="max-w-md text-sm leading-relaxed text-slate-300">
              Sign in to submit requests, approve work, onboard joiners and check policy answers — scoped to your role.
            </p>
          </div>

          <div className="grid gap-6 pt-2 sm:grid-cols-2">
            <div className="flex items-start gap-3">
              <Send className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />
              <div>
                <div className="text-xs font-bold">Automatic routing</div>
                <p className="mt-1 text-xs leading-relaxed text-slate-400">
                  Plain-language requests classified to department, priority and SLA.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <BookOpen className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />
              <div>
                <div className="text-xs font-bold">Policy answers</div>
                <p className="mt-1 text-xs leading-relaxed text-slate-400">
                  Answers drawn only from approved policy documents, with the source cited.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <Users className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />
              <div>
                <div className="text-xs font-bold">Onboarding</div>
                <p className="mt-1 text-xs leading-relaxed text-slate-400">
                  One joiner entry creates assigned tasks across HR, IT, Admin, Finance and L&amp;D.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />
              <div>
                <div className="text-xs font-bold">Tasks &amp; ProblemRadar</div>
                <p className="mt-1 text-xs leading-relaxed text-slate-400">
                  Assign work, track blockers, and spot repeated problems before they grow.
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="pt-8 text-[11px] text-slate-500">
          PeopleFlow AI · Enterprise RBAC, Audit Logs &amp; Human-Reviewed Workflows
        </div>
      </div>

      {/* Right Crisp White Form Panel */}
      <div className="flex flex-col justify-center bg-white p-6 sm:p-12 lg:p-14">
        <div className="mx-auto w-full max-w-md space-y-6">
          <div className="flex items-center justify-between">
            <Link href="/" className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-500 hover:text-slate-900">
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to home page
            </Link>

            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs font-semibold">
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className={`rounded-md px-3 py-1.5 transition-colors ${
                  mode === "login" ? "bg-white text-slate-900 shadow-sm" : "text-slate-500 hover:text-slate-900"
                }`}
              >
                Sign in
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setError(null);
                }}
                className={`rounded-md px-3 py-1.5 transition-colors ${
                  mode === "register" ? "bg-[#0F766E] text-white shadow-sm" : "text-slate-500 hover:text-slate-900"
                }`}
              >
                Create account
              </button>
            </div>
          </div>

          {error && (
            <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
              {error}
            </div>
          )}

          {mode === "register" ? (
            <div className="space-y-5">
              <div>
                <h2 className="text-2xl font-bold tracking-tight text-slate-900">Create account</h2>
                <p className="mt-1 text-xs leading-relaxed text-slate-500">
                  Join PeopleFlow as an Employee. You will be signed in immediately, added to the Employees directory,
                  and HR/Managers will be able to assign you tasks.
                </p>
              </div>

              <form onSubmit={handleRegister} className="space-y-4">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-800">Full name</label>
                  <Input
                    required
                    value={regName}
                    onChange={(e) => setRegName(e.target.value)}
                    placeholder="e.g. Ananya Sharma"
                    className="h-10 border-slate-300 focus-visible:ring-[#0F766E]"
                  />
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-800">Email</label>
                  <Input
                    type="email"
                    required
                    value={regEmail}
                    onChange={(e) => setRegEmail(e.target.value)}
                    placeholder="e.g. ananya@example.com"
                    className="h-10 border-slate-300 focus-visible:ring-[#0F766E]"
                  />
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <div className="space-y-1.5">
                    <label className="text-xs font-semibold text-slate-800">Department</label>
                    <Select
                      value={regDeptId}
                      onChange={(e) => setRegDeptId(e.target.value)}
                      className="h-10 border-slate-300 focus-visible:ring-[#0F766E]"
                    >
                      {departments.map((d) => (
                        <option key={d.id} value={d.id}>{d.name}</option>
                      ))}
                    </Select>
                  </div>
                  <div className="space-y-1.5">
                    <label className="text-xs font-semibold text-slate-800">Designation</label>
                    <Input
                      required
                      value={regDesignation}
                      onChange={(e) => setRegDesignation(e.target.value)}
                      placeholder="e.g. Software Engineer"
                      className="h-10 border-slate-300 focus-visible:ring-[#0F766E]"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-800">Create password</label>
                  <Input
                    type="password"
                    required
                    minLength={6}
                    value={regPassword}
                    onChange={(e) => setRegPassword(e.target.value)}
                    placeholder="Minimum 6 characters"
                    className="h-10 border-slate-300 focus-visible:ring-[#0F766E]"
                  />
                </div>

                <Button
                  type="submit"
                  size="lg"
                  className="h-11 w-full bg-[#0F766E] text-white hover:bg-[#0D665F]"
                  disabled={submitting}
                >
                  <UserPlus className="h-4 w-4" />
                  {submitting ? "Creating account..." : "Create account and sign in"}
                </Button>
              </form>
            </div>
          ) : (
            <div className="space-y-5">
              <div>
                <h2 className="text-2xl font-bold tracking-tight text-slate-900">Sign in</h2>
                <p className="mt-1 text-xs text-slate-500">
                  Enter your credentials or click any pre-seeded enterprise role below.
                </p>
              </div>

              <form onSubmit={handleLogin} className="space-y-4">
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-800">Work email</label>
                  <Input
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    className="h-10 border-slate-300 focus-visible:ring-[#0F766E]"
                  />
                </div>
                <div className="space-y-1.5">
                  <label className="text-xs font-semibold text-slate-800">Password</label>
                  <Input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="h-10 border-slate-300 focus-visible:ring-[#0F766E]"
                  />
                </div>
                <Button
                  type="submit"
                  size="lg"
                  className="h-11 w-full bg-[#0F766E] text-white hover:bg-[#0D665F]"
                  disabled={submitting}
                >
                  {submitting ? "Signing in..." : "Sign in"}
                </Button>
              </form>

              <div className="border-t border-slate-200 pt-4">
                <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                  <Shield className="h-3.5 w-3.5 text-[#0F766E]" />
                  Quick-fill Demo Role Accounts (Password: Password123!)
                </div>
                <div className="grid max-h-52 grid-cols-2 gap-1.5 overflow-y-auto pr-1">
                  {DEMO_ACCOUNTS.map((acc) => (
                    <button
                      key={acc.email}
                      type="button"
                      onClick={() => {
                        setEmail(acc.email);
                        setPassword("Password123!");
                        setError(null);
                      }}
                      className={`rounded-lg border px-2.5 py-2 text-left text-[11px] transition-colors ${
                        email === acc.email
                          ? "border-[#0F766E] bg-teal-50/70"
                          : "border-slate-200 hover:border-slate-300 hover:bg-slate-50"
                      }`}
                    >
                      <div className="font-bold text-slate-900">{acc.role}</div>
                      <div className="truncate text-slate-500">{acc.name}</div>
                    </button>
                  ))}
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
