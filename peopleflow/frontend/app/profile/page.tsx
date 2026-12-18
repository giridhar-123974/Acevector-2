"use client";

import React, { useState } from "react";
import { UserCircle } from "lucide-react";
import { useAuth } from "@/hooks/useAuth";
import { apiRequest } from "@/services/api";
import { formatDate } from "@/lib/utils";
import { Button, Card, CardContent, CardHeader, CardTitle, Input, StatusBadge } from "@/components/ui/primitives";

export default function ProfilePage() {
  const { user, refreshUser } = useAuth();
  const emp = user?.employee;
  const [phone, setPhone] = useState(emp?.phone || "");
  const [location, setLocation] = useState(emp?.location || "");
  const [saved, setSaved] = useState(false);

  if (!user || !emp) {
    return <div className="text-sm text-muted-foreground">No employee profile loaded.</div>;
  }

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaved(false);
    await apiRequest(`/employees/${emp.id}`, {
      method: "PATCH",
      body: JSON.stringify({ phone, location }),
    });
    await refreshUser();
    setSaved(true);
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">My Employee Profile</h1>
        <p className="text-sm text-muted-foreground">
          Employment record, reporting line, and role permissions.
        </p>
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <UserCircle className="h-10 w-10 text-primary" />
              <div>
                <CardTitle>{emp.full_name}</CardTitle>
                <p className="text-xs text-muted-foreground">
                  {emp.employee_code} · {emp.designation} · {emp.department_name}
                </p>
              </div>
            </div>
            <StatusBadge status={emp.employment_status} />
          </div>
        </CardHeader>
        <CardContent className="grid gap-4 text-xs sm:grid-cols-2">
          <div>
            <span className="text-muted-foreground">Work Email</span>
            <p className="font-semibold">{emp.email}</p>
          </div>
          <div>
            <span className="text-muted-foreground">Role</span>
            <p className="font-semibold">{user.role.name}</p>
          </div>
          <div>
            <span className="text-muted-foreground">Reporting Manager</span>
            <p className="font-semibold">{emp.manager_name || "Executive Leadership"}</p>
          </div>
          <div>
            <span className="text-muted-foreground">Joining Date</span>
            <p className="font-semibold">{formatDate(emp.joining_date)}</p>
          </div>
          <div>
            <span className="text-muted-foreground">Bank Account (Masked)</span>
            <p className="font-semibold">{emp.bank_account_last4 ? `•••• ${emp.bank_account_last4}` : "—"}</p>
          </div>
          <div>
            <span className="text-muted-foreground">Tax ID (Masked)</span>
            <p className="font-semibold">{emp.tax_identifier_masked || "—"}</p>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Update Contact Details</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSave} className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <label className="text-xs font-medium">Phone</label>
              <Input value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-medium">Office Location</label>
              <Input value={location} onChange={(e) => setLocation(e.target.value)} />
            </div>
            <div className="sm:col-span-2 flex items-center justify-between">
              {saved ? <span className="text-xs text-emerald-600">Profile updated.</span> : <span />}
              <Button type="submit">Save Changes</Button>
            </div>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
