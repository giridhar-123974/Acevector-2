"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Search, UserPlus } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDate } from "@/lib/utils";
import type { Department, EmployeeDetail, Role } from "@/types";
import {
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Input,
  Select,
  StatusBadge,
} from "@/components/ui/primitives";

export default function EmployeesDirectoryPage() {
  const { hasPermission } = useAuth();
  const canManage = hasPermission("employees:manage");

  const [employees, setEmployees] = useState<EmployeeDetail[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [roles, setRoles] = useState<Role[]>([]);

  const [search, setSearch] = useState("");
  const [deptFilter, setDeptFilter] = useState("");
  const [roleFilter, setRoleFilter] = useState("");
  const [showCreate, setShowCreate] = useState(false);

  // Create form
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [designation, setDesignation] = useState("");
  const [deptId, setDeptId] = useState("");
  const [roleCode, setRoleCode] = useState("employee");
  const [joiningDate, setJoiningDate] = useState("2026-12-28");
  const [skillsText, setSkillsText] = useState("");
  const [error, setError] = useState<string | null>(null);

  const loadDirectory = async () => {
    const params = new URLSearchParams();
    if (deptFilter) params.set("department_id", deptFilter);
    if (roleFilter) params.set("role_code", roleFilter);
    if (search.trim()) params.set("search", search.trim());

    const [eList, dList, rList] = await Promise.all([
      apiRequest<EmployeeDetail[]>(`/employees?${params.toString()}`),
      apiRequest<Department[]>("/departments"),
      apiRequest<Role[]>("/auth/roles"),
    ]);
    setEmployees(eList);
    setDepartments(dList);
    setRoles(rList);
    if (!deptId && dList.length > 0) setDeptId(String(dList[0].id));
  };

  useEffect(() => {
    loadDirectory();
  }, [deptFilter, roleFilter]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      await apiRequest("/employees", {
        method: "POST",
        body: JSON.stringify({
          full_name: fullName,
          email,
          designation,
          department_id: Number(deptId),
          role_code: roleCode,
          joining_date: joiningDate,
          skills: skillsText
            .split(",")
            .map((s) => s.trim())
            .filter(Boolean),
          trigger_onboarding: true,
        }),
      });
      setFullName("");
      setEmail("");
      setDesignation("");
      setSkillsText("");
      setShowCreate(false);
      await loadDirectory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to create employee");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Employee Directory</h1>
          <p className="text-sm text-muted-foreground">
            Search workforce records, teams, reporting lines, and open multi-tab employee profiles.
          </p>
        </div>
        {canManage && (
          <Button onClick={() => setShowCreate(!showCreate)}>
            <UserPlus className="h-4 w-4" />
            {showCreate ? "Close Form" : "Add Employee"}
          </Button>
        )}
      </div>

      {canManage && showCreate && (
        <Card>
          <CardHeader>
            <CardTitle>Add Employee & Trigger Automated Onboarding</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleCreate} className="grid gap-3 text-sm sm:grid-cols-2">
              {error && (
                <div className="sm:col-span-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
                  {error}
                </div>
              )}
              <Input required placeholder="Full Name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
              <Input required type="email" placeholder="Work Email" value={email} onChange={(e) => setEmail(e.target.value)} />
              <Input required placeholder="Job Designation" value={designation} onChange={(e) => setDesignation(e.target.value)} />
              <Select value={deptId} onChange={(e) => setDeptId(e.target.value)}>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </Select>
              <Select value={roleCode} onChange={(e) => setRoleCode(e.target.value)}>
                {roles.map((r) => (
                  <option key={r.code} value={r.code}>{r.name}</option>
                ))}
              </Select>
              <Input required type="date" value={joiningDate} onChange={(e) => setJoiningDate(e.target.value)} />
              <Input
                className="sm:col-span-2"
                placeholder="Skills (comma-separated, e.g. React, Python, SQL)"
                value={skillsText}
                onChange={(e) => setSkillsText(e.target.value)}
              />
              <div className="sm:col-span-2 flex justify-end">
                <Button type="submit">Create Employee</Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardContent className="grid gap-3 p-4 sm:grid-cols-3">
          <Select value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)}>
            <option value="">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </Select>
          <Select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)}>
            <option value="">All Roles</option>
            {roles.map((r) => (
              <option key={r.code} value={r.code}>{r.name}</option>
            ))}
          </Select>
          <div className="flex gap-2">
            <Input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search name, code, designation..."
            />
            <Button size="sm" variant="outline" onClick={loadDirectory}>
              <Search className="h-4 w-4" />
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardContent className="p-0 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-border bg-muted/50 text-muted-foreground">
              <tr>
                <th className="px-4 py-3 font-medium">Employee</th>
                <th className="px-4 py-3 font-medium">Code</th>
                <th className="px-4 py-3 font-medium">Department / Team</th>
                <th className="px-4 py-3 font-medium">Designation</th>
                <th className="px-4 py-3 font-medium">Joining Date</th>
                <th className="px-4 py-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {employees.map((emp) => (
                <tr key={emp.id} className="hover:bg-muted/30">
                  <td className="px-4 py-3">
                    <Link href={`/employees/${emp.id}`} className="font-semibold text-sm text-primary hover:underline">
                      {emp.full_name}
                    </Link>
                    <div className="text-[11px] text-muted-foreground">{emp.email}</div>
                  </td>
                  <td className="px-4 py-3 font-mono">{emp.employee_code}</td>
                  <td className="px-4 py-3">
                    <div>{emp.department_name}</div>
                    {emp.team_name && <div className="text-[11px] text-muted-foreground">{emp.team_name}</div>}
                  </td>
                  <td className="px-4 py-3">{emp.designation}</td>
                  <td className="px-4 py-3">{formatDate(emp.joining_date)}</td>
                  <td className="px-4 py-3"><StatusBadge status={emp.employment_status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
