"""End-to-end tests for Intelligent Task Management, ProblemRadar, AI Assistant, Goals, CSV Export, and 10+ Roles."""


def test_scenario_a_full_task_lifecycle_and_self_approval_block(client, auth_headers):
    hr_headers = auth_headers("hradmin@peopleflow.demo")
    emp_headers = auth_headers("employee@peopleflow.demo")
    mgr_headers = auth_headers("manager@peopleflow.demo")

    # 1-3: HR creates and assigns a task to employee Aarav Sharma (id resolution via directory)
    emps = client.get("/api/v1/employees?search=employee@peopleflow.demo", headers=hr_headers).json()
    aarav_id = emps[0]["id"]
    it_dept_id = emps[0]["department_id"]

    create_resp = client.post(
        "/api/v1/tasks",
        headers=hr_headers,
        json={
            "title": "Prepare Q4 Security Audit Checklist",
            "description": "Compile security checklist across backend services.",
            "instructions": "Attach verification report before submission.",
            "department_id": it_dept_id,
            "assigned_to_employee_id": aarav_id,
            "priority": "High",
            "due_date": "2026-12-30",
            "estimated_hours": 8.0,
            "approval_required": True,
            "related_project": "SOC2 Readiness",
            "subtasks": [{"id": "s1", "title": "Verify JWT config", "done": False}],
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    task_id = create_resp.json()["id"]

    # 4-5: Employee sees task
    my_tasks = client.get("/api/v1/tasks?mine_only=true", headers=emp_headers).json()
    assert any(t["id"] == task_id for t in my_tasks)

    # 6-8: Employee starts task, updates progress to 60%, and reports blocker
    u1 = client.post(
        f"/api/v1/tasks/{task_id}/updates",
        headers=emp_headers,
        json={
            "status": "In Progress",
            "progress_percent": 60,
            "notes": "Completed API middleware audit.",
        },
    )
    assert u1.status_code == 200
    assert u1.json()["progress_percent"] == 60

    u2 = client.post(
        f"/api/v1/tasks/{task_id}/updates",
        headers=emp_headers,
        json={
            "status": "Blocked",
            "progress_percent": 60,
            "notes": "Need production log schema.",
            "blocker_reason": "Waiting for DevOps log index access.",
        },
    )
    assert u2.status_code == 200
    assert u2.json()["status"] == "Blocked"

    # Employee cannot mark approval_required task Completed directly or self-approve
    direct_complete = client.post(
        f"/api/v1/tasks/{task_id}/updates",
        headers=emp_headers,
        json={"status": "Completed", "progress_percent": 100},
    )
    assert direct_complete.status_code == 400

    self_approve = client.post(
        f"/api/v1/tasks/{task_id}/approve",
        headers=emp_headers,
        json={"comments": "Trying to self-approve"},
    )
    assert self_approve.status_code == 403

    # 11-12: Employee completes and submits for review
    submit = client.post(
        f"/api/v1/tasks/{task_id}/submit",
        headers=emp_headers,
        json={"notes": "Checklist verified and ready for manager review."},
    )
    assert submit.status_code == 200
    assert submit.json()["status"] == "Submitted for Review"

    # 13-15: Manager rejects with change request, employee resubmits, Manager approves -> Completed
    req_changes = client.post(
        f"/api/v1/tasks/{task_id}/reject",
        headers=mgr_headers,
        json={"comments": "Please add rate-limiter verification.", "request_changes": True},
    )
    assert req_changes.status_code == 200
    assert req_changes.json()["status"] == "Changes Requested"

    resubmit = client.post(
        f"/api/v1/tasks/{task_id}/submit",
        headers=emp_headers,
        json={"notes": "Added rate-limiter check."},
    )
    assert resubmit.status_code == 200

    approve = client.post(
        f"/api/v1/tasks/{task_id}/approve",
        headers=mgr_headers,
        json={"comments": "Approved. Great thoroughness."},
    )
    assert approve.status_code == 200
    assert approve.json()["status"] == "Completed"
    assert len(approve.json()["updates"]) >= 5
    assert len(approve.json()["approvals"]) == 2


def test_scenario_e_problem_radar_and_ai_assistant(client, auth_headers):
    emp_headers = auth_headers("employee@peopleflow.demo")
    mgr_headers = auth_headers("manager@peopleflow.demo")
    exec_headers = auth_headers("exec@peopleflow.demo")

    # AI Assistant: vague prompt asks clarification; policy question routes to RAG; laptop prompt classifies
    vague = client.post("/api/v1/ai/assistant", headers=emp_headers, json={"message": "help"})
    assert vague.status_code == 200
    assert vague.json()["needs_more_info"] is True

    policy_q = client.post(
        "/api/v1/ai/assistant",
        headers=emp_headers,
        json={"message": "What is the leave policy?"},
    )
    assert policy_q.status_code == 200
    assert policy_q.json()["mode"] == "policy_answer"

    classify = client.post(
        "/api/v1/ai/classify-request",
        headers=emp_headers,
        json={"message": "I need a new laptop for work."},
    )
    assert classify.status_code == 200
    assert classify.json()["department"] == "IT"
    assert classify.json()["requires_approval"] is True

    # ProblemRadar detects repeated SSO/email cluster and blocked tasks from DB
    radar = client.get("/api/v1/ai/problem-radar", headers=mgr_headers)
    assert radar.status_code == 200
    radar_data = radar.json()
    assert radar_data["total_signals"] >= 1
    assert any(s["requires_human_review"] is True for s in radar_data["signals"])

    # Employee blocked from ProblemRadar
    emp_radar = client.get("/api/v1/ai/problem-radar", headers=emp_headers)
    assert emp_radar.status_code == 403

    # Senior Management can view org analytics and CSV export
    exec_summary = client.get("/api/v1/analytics/summary", headers=exec_headers)
    assert exec_summary.status_code == 200
    assert exec_summary.json()["total_employees"] >= 15
    assert exec_summary.json()["total_tasks"] >= 5

    csv_resp = client.get("/api/v1/analytics/export.csv?report_type=tasks", headers=exec_headers)
    assert csv_resp.status_code == 200
    assert "Task Number,Title,Department" in csv_resp.text

    pdf_resp = client.get("/api/v1/analytics/export.pdf", headers=exec_headers)
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"].startswith("application/pdf")
    assert pdf_resp.content.startswith(b"%PDF")


def test_performance_goals_and_employee_directory_privacy(client, auth_headers):
    emp_headers = auth_headers("employee@peopleflow.demo")
    emp2_headers = auth_headers("employee2@peopleflow.demo")
    mgr_headers = auth_headers("manager@peopleflow.demo")
    tl_headers = auth_headers("teamlead1@peopleflow.demo")
    ld_headers = auth_headers("ldstaff@peopleflow.demo")

    # Goals: employee sees own goals, cannot view employee2's goals
    own_goals = client.get("/api/v1/goals", headers=emp_headers)
    assert own_goals.status_code == 200
    assert len(own_goals.json()) >= 1

    emps = client.get("/api/v1/employees?search=employee2@peopleflow.demo", headers=mgr_headers).json()
    emp2_id = emps[0]["id"]
    forbidden_goal = client.get(f"/api/v1/goals?employee_id={emp2_id}", headers=emp_headers)
    assert forbidden_goal.status_code == 403

    # Employee cannot view another employee's activity bundle
    forbidden_act = client.get(f"/api/v1/employees/{emp2_id}/activity", headers=emp_headers)
    assert forbidden_act.status_code == 403

    # Team leader and L&D staff can authenticate and access their authorized scopes
    tl_me = client.get("/api/v1/auth/me", headers=tl_headers)
    assert tl_me.status_code == 200
    assert tl_me.json()["role"]["code"] == "team_leader"

    ld_me = client.get("/api/v1/auth/me", headers=ld_headers)
    assert ld_me.status_code == 200
    assert ld_me.json()["role"]["code"] == "ld_staff"

    emp2_tasks = client.get("/api/v1/tasks?mine_only=true", headers=emp2_headers)
    assert emp2_tasks.status_code == 200


def test_public_account_registration_and_login(client):
    depts = client.get("/api/v1/auth/public-departments")
    assert depts.status_code == 200
    assert len(depts.json()) >= 6
    first_dept_id = depts.json()[0]["id"]

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Riya Sen",
            "email": "riya.sen@peopleflow.demo",
            "password": "Password123!",
            "department_id": first_dept_id,
            "designation": "Product Analyst",
            "location": "Remote",
        },
    )
    assert reg.status_code == 201, reg.text
    body = reg.json()
    assert body["user"]["role"]["code"] == "employee"
    assert body["user"]["employee"]["full_name"] == "Riya Sen"

    # Duplicate email returns 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Riya Sen",
            "email": "riya.sen@peopleflow.demo",
            "password": "Password123!",
            "department_id": first_dept_id,
        },
    )
    assert dup.status_code == 409

    # Newly registered account can authenticate and use protected APIs
    hdrs = {"Authorization": f"Bearer {body['access_token']}"}
    me = client.get("/api/v1/auth/me", headers=hdrs)
    assert me.status_code == 200
    assert me.json()["email"] == "riya.sen@peopleflow.demo"
