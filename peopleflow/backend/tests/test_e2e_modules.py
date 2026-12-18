"""Comprehensive integration tests for RBAC, requests, RAG, workflows, onboarding, payroll privacy, DSAR, and all 5 demos."""


def test_authentication_and_profile(client, auth_headers):
    bad = client.post("/api/v1/auth/login", json={"email": "employee@peopleflow.demo", "password": "WrongPassword"})
    assert bad.status_code == 401

    headers = auth_headers("employee@peopleflow.demo")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    data = me.json()
    assert data["email"] == "employee@peopleflow.demo"
    assert data["role"]["code"] == "employee"
    assert data["employee"]["employee_code"] == "PF-1008"

    logout = client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 200


def test_demo1_it_request_and_manual_correction(client, auth_headers):
    emp_headers = auth_headers("employee@peopleflow.demo")
    mgr_headers = auth_headers("manager@peopleflow.demo")
    it_headers = auth_headers("itsupport@peopleflow.demo")

    # Demo 1: Employee submits natural language IT laptop request
    req_resp = client.post(
        "/api/v1/requests",
        headers=emp_headers,
        json={"message": "I need a laptop for my new project."},
    )
    assert req_resp.status_code == 201, req_resp.text
    req_data = req_resp.json()
    assert req_data["department_name"] == "IT"
    assert req_data["category"] == "Hardware Request"
    assert req_data["requires_approval"] is True
    assert req_data["status"] == "Pending Approval"
    ticket_id = req_data["ticket"]["id"]

    # Manager views pending approval and approves
    app_list = client.get("/api/v1/approvals?status=Pending", headers=mgr_headers)
    assert app_list.status_code == 200
    matching = [a for a in app_list.json() if a["ticket_id"] == ticket_id]
    assert len(matching) == 1

    decide = client.post(
        f"/api/v1/approvals/{matching[0]['id']}/decide",
        headers=mgr_headers,
        json={"decision": "Approved", "comments": "Approved for Q1 project delivery."},
    )
    assert decide.status_code == 200
    assert decide.json()["status"] == "Approved"

    # IT Support updates ticket to Resolved
    t_upd = client.patch(
        f"/api/v1/tickets/{ticket_id}",
        headers=it_headers,
        json={"status": "Resolved", "resolution_notes": "Assigned MacBook Pro 14-inch."},
    )
    assert t_upd.status_code == 200
    assert t_upd.json()["status"] == "Resolved"

    # Employee received notifications
    notifs = client.get("/api/v1/notifications", headers=emp_headers)
    assert notifs.status_code == 200
    assert len(notifs.json()) >= 2

    # Manual reclassification override test
    reclass = client.post(
        f"/api/v1/requests/{req_data['id']}/reclassify",
        headers=it_headers,
        json={"department": "Admin", "reason": "Requires desk dock setup by Admin first."},
    )
    assert reclass.status_code == 200
    assert reclass.json()["was_manually_corrected"] is True
    assert reclass.json()["department_name"] == "Admin"


def test_demo2_policy_rag_and_draft_isolation(client, auth_headers):
    emp_headers = auth_headers("employee@peopleflow.demo")
    hr_admin_headers = auth_headers("hradmin@peopleflow.demo")

    # Create an UNPUBLISHED draft policy -> must NOT be exposed in RAG answers
    draft = client.post(
        "/api/v1/policies/text",
        headers=hr_admin_headers,
        json={
            "code": "POL-DRAFT-SECRET",
            "title": "Draft Sabbatical Policy",
            "category": "Leave Policy",
            "content_text": "Draft rule: Employees get 99 days of paid sabbatical after 1 month.",
            "publish_immediately": False,
        },
    )
    assert draft.status_code == 201

    # Demo 2: Employee asks leave question -> gets grounded answer from APPROVED policy only
    ask = client.post(
        "/api/v1/policies/ask",
        headers=emp_headers,
        json={"question": "How many annual leaves can I take?"},
    )
    assert ask.status_code == 200
    body = ask.json()
    assert body["answered"] is True
    assert "18" in body["answer"]
    assert "99" not in body["answer"]
    assert len(body["citations"]) >= 1
    assert body["suggested_action"]["route"] == "/leave"

    # Uncovered question -> does not invent answer
    unknown = client.post(
        "/api/v1/policies/ask",
        headers=emp_headers,
        json={"question": "What is our company submarine parking stipend?"},
    )
    assert unknown.status_code == 200
    assert unknown.json()["answered"] is False
    assert unknown.json()["suggest_create_request"] is True


def test_demo3_onboarding_creation_and_department_task_permissions(client, auth_headers):
    hr_headers = auth_headers("hradmin@peopleflow.demo")
    it_headers = auth_headers("itsupport@peopleflow.demo")
    emp_headers = auth_headers("employee@peopleflow.demo")

    # Demo 3: HR creates a new employee -> onboarding workflow auto-generated
    create_emp = client.post(
        "/api/v1/employees",
        headers=hr_headers,
        json={
            "full_name": "Neha Kapoor",
            "email": "neha.kapoor@peopleflow.demo",
            "role_code": "employee",
            "department_id": 2,
            "designation": "Product Designer",
            "joining_date": "2026-12-28",
            "trigger_onboarding": True,
        },
    )
    assert create_emp.status_code == 201, create_emp.text
    neha_id = create_emp.json()["id"]

    # Standard employee cannot create employees
    forbidden_create = client.post(
        "/api/v1/employees",
        headers=emp_headers,
        json={
            "full_name": "Unauthorized User",
            "email": "unauth@peopleflow.demo",
            "department_id": 2,
            "designation": "Engineer",
            "joining_date": "2026-12-28",
        },
    )
    assert forbidden_create.status_code == 403

    ob_list = client.get("/api/v1/onboarding", headers=hr_headers)
    assert ob_list.status_code == 200
    neha_ob = [r for r in ob_list.json() if r["employee_id"] == neha_id][0]
    assert neha_ob["total_tasks"] >= 15
    it_task = [t for t in neha_ob["tasks"] if t["owner_department"] == "IT"][0]
    hr_task = [t for t in neha_ob["tasks"] if t["owner_department"] == "HR"][0]

    # IT Support can complete IT task, but CANNOT complete HR-owned task
    ok_it = client.patch(
        f"/api/v1/onboarding/tasks/{it_task['id']}",
        headers=it_headers,
        json={"status": "Completed", "completion_notes": "Laptop provisioned."},
    )
    assert ok_it.status_code == 200

    blocked_hr = client.patch(
        f"/api/v1/onboarding/tasks/{hr_task['id']}",
        headers=it_headers,
        json={"status": "Completed"},
    )
    assert blocked_hr.status_code == 403


def test_demo4_multistep_reimbursement_approval_workflow(client, auth_headers):
    emp_headers = auth_headers("employee@peopleflow.demo")
    mgr_headers = auth_headers("manager@peopleflow.demo")
    fin_headers = auth_headers("finance@peopleflow.demo")

    # Demo 4: Employee submits reimbursement request (2-step: Manager -> Finance)
    resp = client.post(
        "/api/v1/requests",
        headers=emp_headers,
        json={"message": "I want reimbursement for my client travel hotel bill and flight invoice."},
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["department_name"] == "Finance"
    assert data["requires_approval"] is True
    ticket_id = data["ticket"]["id"]

    # Step 1: Manager approves -> routes to Finance Step 2
    mgr_apps = [a for a in client.get("/api/v1/approvals?status=Pending", headers=mgr_headers).json() if a["ticket_id"] == ticket_id]
    assert len(mgr_apps) == 1
    step1 = client.post(
        f"/api/v1/approvals/{mgr_apps[0]['id']}/decide",
        headers=mgr_headers,
        json={"decision": "Approved", "comments": "Verified client travel."},
    )
    assert step1.status_code == 200

    # Step 2: Finance approves -> ticket moves to Approved/Assigned
    fin_apps = [a for a in client.get("/api/v1/approvals?status=Pending", headers=fin_headers).json() if a["ticket_id"] == ticket_id]
    assert len(fin_apps) == 1
    step2 = client.post(
        f"/api/v1/approvals/{fin_apps[0]['id']}/decide",
        headers=fin_headers,
        json={"decision": "Approved", "comments": "Receipts verified for next payroll payout."},
    )
    assert step2.status_code == 200

    ticket = client.get(f"/api/v1/tickets/{ticket_id}", headers=fin_headers).json()
    assert ticket["status"] in {"Approved", "Assigned"}


def test_demo5_dsar_workflow_and_strict_authorization(client, auth_headers):
    emp_headers = auth_headers("employee@peopleflow.demo")
    it_headers = auth_headers("itsupport@peopleflow.demo")
    hr_mgr_headers = auth_headers("hrmanager@peopleflow.demo")

    # Demo 5: Employee submits DSAR
    create = client.post(
        "/api/v1/dsar",
        headers=emp_headers,
        json={
            "request_category": "access",
            "jurisdiction": "GDPR / Configurable 30-day",
            "legal_deadline_days": 30,
            "scope_details": "Requesting copy of all personal employment, payroll, and IT logs.",
        },
    )
    assert create.status_code == 201
    dsar_id = create.json()["id"]
    assert create.json()["identity_verification_status"] == "Pending"

    # Unauthorized IT Support cannot view employee's DSAR
    forbidden_view = client.get(f"/api/v1/dsar/{dsar_id}", headers=it_headers)
    assert forbidden_view.status_code == 403

    # Cannot deliver before identity verification & human review
    early_deliver = client.post(f"/api/v1/dsar/{dsar_id}/deliver", headers=hr_mgr_headers)
    assert early_deliver.status_code == 400

    # Identity verification
    verify = client.post(
        f"/api/v1/dsar/{dsar_id}/verify-identity",
        headers=hr_mgr_headers,
        json={"verified": True, "notes": "Verified employee badge & MFA."},
    )
    assert verify.status_code == 200
    assert verify.json()["identity_verification_status"] == "Verified"

    # Data collection + Redaction + Mandatory Human Review
    review = client.patch(
        f"/api/v1/dsar/{dsar_id}",
        headers=hr_mgr_headers,
        json={
            "status": "Approved for Delivery",
            "collected_summary": "Compiled HRMS, Payroll, and SSO records.",
            "redaction_notes": "Redacted third-party manager commentary.",
            "mark_human_reviewed": True,
        },
    )
    assert review.status_code == 200
    assert review.json()["human_reviewed_at"] is not None

    # Secure delivery
    deliver = client.post(f"/api/v1/dsar/{dsar_id}/deliver", headers=hr_mgr_headers)
    assert deliver.status_code == 200
    assert deliver.json()["delivery_status"] == "Securely Delivered"
    assert deliver.json()["status"] == "Closed"


def test_payroll_privacy_and_leave_and_integrations_and_analytics(client, auth_headers):
    emp_headers = auth_headers("employee@peopleflow.demo")
    mgr_headers = auth_headers("manager@peopleflow.demo")
    fin_headers = auth_headers("finance@peopleflow.demo")
    sa_headers = auth_headers("superadmin@peopleflow.demo")

    # Payroll privacy: employee and manager CANNOT view another employee's payslip
    own_payslips = client.get("/api/v1/payroll/payslips", headers=emp_headers)
    assert own_payslips.status_code == 200
    assert len(own_payslips.json()) >= 1

    blocked_mgr = client.get("/api/v1/payroll/payslips?employee_id=8", headers=mgr_headers)
    assert blocked_mgr.status_code == 403

    fin_allowed = client.get("/api/v1/payroll/payslips?employee_id=8", headers=fin_headers)
    assert fin_allowed.status_code == 200

    # Leave application & approval
    leave_apply = client.post(
        "/api/v1/leave",
        headers=emp_headers,
        json={
            "leave_type": "Annual",
            "start_date": "2026-12-21",
            "end_date": "2026-12-22",
            "reason": "Family travel",
        },
    )
    assert leave_apply.status_code == 201
    leave_id = leave_apply.json()["id"]
    assert leave_apply.json()["total_days"] == 2.0

    leave_approve = client.post(
        f"/api/v1/leave/{leave_id}/decide",
        headers=mgr_headers,
        json={"decision": "Approved", "comment": "Enjoy your time off."},
    )
    assert leave_approve.status_code == 200
    assert leave_approve.json()["status"] == "Approved"

    # Integration idempotency and mock labeling
    exec1 = client.post(
        "/api/v1/integrations/keka_hrms/execute",
        headers=sa_headers,
        json={"action": "sync_employee", "payload": {"employee_code": "PF-1008"}, "idempotency_key": "idem-test-1"},
    )
    assert exec1.status_code == 200
    assert exec1.json()["status"] == "mock_executed"
    exec2 = client.post(
        "/api/v1/integrations/keka_hrms/execute",
        headers=sa_headers,
        json={"action": "sync_employee", "payload": {"employee_code": "PF-1008"}, "idempotency_key": "idem-test-1"},
    )
    assert exec2.status_code == 200
    assert exec2.json()["id"] == exec1.json()["id"]

    # Real DB-backed analytics and audit logs
    analytics = client.get("/api/v1/analytics/summary", headers=sa_headers)
    assert analytics.status_code == 200
    assert analytics.json()["total_requests"] >= 2

    audit = client.get("/api/v1/audit", headers=sa_headers)
    assert audit.status_code == 200
    assert len(audit.json()) >= 5
