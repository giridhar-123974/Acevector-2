"""Idempotent synthetic seed data for PeopleFlow AI demonstration and testing."""

from datetime import date, datetime, timedelta, timezone
from typing import Dict

from app.ai.rag import index_policy_version
from app.core.permissions import ALL_PERMISSIONS, ROLE_METADATA, ROLE_PERMISSIONS
from app.core.security import hash_password
from app.models.auth import Department, Employee, Permission, Role, Team, User
from app.models.dsar import DataSource
from app.models.knowledge import Policy, PolicyVersion
from app.models.leave import HolidayCalendar, LeaveBalance
from app.models.operations import Integration, Notification
from app.models.payroll import PayrollCalendarEvent, PayrollRecord
from app.models.performance import EmployeeGoal, PerformanceFeedback, PerformanceReview
from app.models.requests import EmployeeRequest, Ticket
from app.models.tasks import Task, TaskApproval, TaskUpdate
from app.models.workflows import Approval, Workflow, WorkflowStep
from app.services.onboarding_service import create_onboarding_for_employee
from sqlalchemy.orm import Session


DEMO_PASSWORD = "Password123!"


def seed_database(db: Session) -> Dict[str, int]:
    """Seed RBAC, departments, teams, demo organization accounts, tasks, requests, policies, goals, and integrations."""
    # 1. Permissions
    perm_map: Dict[str, Permission] = {}
    for code in ALL_PERMISSIONS:
        perm = db.query(Permission).filter(Permission.code == code).first()
        if not perm:
            perm = Permission(code=code, description=f"Permission {code}")
            db.add(perm)
            db.flush()
        perm_map[code] = perm

    # 2. Roles (10 requested roles + hr_manager)
    role_map: Dict[str, Role] = {}
    for code, meta in ROLE_METADATA.items():
        role = db.query(Role).filter(Role.code == code).first()
        if not role:
            role = Role(code=code, name=meta["name"], description=meta["description"])
            db.add(role)
            db.flush()
        role.permissions = [perm_map[p] for p in sorted(ROLE_PERMISSIONS[code]) if p in perm_map]
        role_map[code] = role

    # 3. Departments (HR, IT, Finance, Admin, L&D, Operations, Sales, Marketing, Payroll)
    dept_defs = [
        ("HR", "HR", "People operations, onboarding, leave, and policy compliance", 24),
        ("IT", "IT", "Hardware provisioning, software licenses, email, and endpoint security", 16),
        ("ADMIN", "Admin", "Facilities, workspace seating, physical access badges, and maintenance", 24),
        ("FINANCE", "Finance", "Expense reimbursements, vendor billing, and procurement approvals", 48),
        ("PAYROLL", "Payroll", "Payslips, salary credits, tax deductions, and bank updates", 24),
        ("LD", "Learning and Development", "Induction, compliance training, and upskilling", 48),
        ("OPERATIONS", "Operations", "Business operations, vendor coordination, and execution SLA tracking", 24),
        ("SALES", "Sales", "Enterprise revenue operations and account coordination", 24),
        ("MARKETING", "Marketing", "Brand campaigns, product launches, and content operations", 24),
    ]
    dept_map: Dict[str, Department] = {}
    for code, name, desc, sla in dept_defs:
        dept = db.query(Department).filter(Department.code == code).first()
        if not dept:
            dept = Department(code=code, name=name, description=desc, sla_hours=sla)
            db.add(dept)
            db.flush()
        dept_map[code] = dept

    # 4. Teams
    team_defs = [
        ("TEAM_PLATFORM", "Platform Engineering", "IT", "Core product and internal workflow engineering"),
        ("TEAM_IT_OPS", "Cloud & IT Support", "IT", "Endpoint provisioning, SSO, and workplace IT"),
        ("TEAM_PEOPLE_OPS", "People Operations", "HR", "Onboarding, employee relations, and policy governance"),
        ("TEAM_OPS_DELIVERY", "Business Operations", "OPERATIONS", "Cross-functional operational execution"),
    ]
    team_map: Dict[str, Team] = {}
    for tcode, tname, dcode, tdesc in team_defs:
        team = db.query(Team).filter(Team.code == tcode).first()
        if not team:
            team = Team(code=tcode, name=tname, department_id=dept_map[dcode].id, description=tdesc)
            db.add(team)
            db.flush()
        team_map[tcode] = team

    # 5. Demo Organization Accounts (1 Super Admin, 1 HR Admin, 1 HR Manager, 2 Dept Managers, 2 Team Leaders, Dept Staff, Multiple Employees, 1 Senior Mgmt)
    demo_accounts = [
        {
            "email": "superadmin@peopleflow.demo",
            "full_name": "Ananya Rao",
            "role_code": "super_admin",
            "dept_code": "HR",
            "team_code": "TEAM_PEOPLE_OPS",
            "code": "PF-1001",
            "designation": "VP of People & Systems",
            "manager_email": None,
            "joining_date": date(2023, 1, 15),
            "skills": ["Governance", "Enterprise Architecture", "HRIS"],
        },
        {
            "email": "exec@peopleflow.demo",
            "full_name": "Rajeshwar Iyer",
            "role_code": "senior_management",
            "dept_code": "OPERATIONS",
            "team_code": "TEAM_OPS_DELIVERY",
            "code": "PF-1000",
            "designation": "Chief Operating Officer",
            "manager_email": None,
            "joining_date": date(2022, 6, 1),
            "skills": ["Executive Strategy", "Operational Excellence"],
        },
        {
            "email": "hrmanager@peopleflow.demo",
            "full_name": "Vikram Mehta",
            "role_code": "hr_manager",
            "dept_code": "HR",
            "team_code": "TEAM_PEOPLE_OPS",
            "code": "PF-1002",
            "designation": "HR Manager & Privacy Officer",
            "manager_email": "superadmin@peopleflow.demo",
            "joining_date": date(2023, 4, 10),
            "skills": ["Compliance", "DSAR", "Employee Relations"],
        },
        {
            "email": "hradmin@peopleflow.demo",
            "full_name": "Priya Nair",
            "role_code": "hr_admin",
            "dept_code": "HR",
            "team_code": "TEAM_PEOPLE_OPS",
            "code": "PF-1003",
            "designation": "HR Operations Specialist",
            "manager_email": "hrmanager@peopleflow.demo",
            "joining_date": date(2024, 2, 1),
            "skills": ["Onboarding", "Policy Management", "HR Ops"],
        },
        {
            "email": "manager@peopleflow.demo",
            "full_name": "Rohan Kulkarni",
            "role_code": "department_manager",
            "dept_code": "IT",
            "team_code": "TEAM_PLATFORM",
            "code": "PF-1004",
            "designation": "Engineering & IT Manager",
            "manager_email": "superadmin@peopleflow.demo",
            "joining_date": date(2023, 6, 12),
            "skills": ["System Architecture", "Team Leadership", "IT Security"],
        },
        {
            "email": "opsmanager@peopleflow.demo",
            "full_name": "Nandini Deshmukh",
            "role_code": "department_manager",
            "dept_code": "OPERATIONS",
            "team_code": "TEAM_OPS_DELIVERY",
            "code": "PF-1009",
            "designation": "Head of Operations & Sales Ops",
            "manager_email": "exec@peopleflow.demo",
            "joining_date": date(2023, 8, 21),
            "skills": ["Process Automation", "Vendor Ops", "SLA Management"],
        },
        {
            "email": "teamlead1@peopleflow.demo",
            "full_name": "Arjun Verma",
            "role_code": "team_leader",
            "dept_code": "IT",
            "team_code": "TEAM_PLATFORM",
            "code": "PF-1010",
            "designation": "Platform Team Leader",
            "manager_email": "manager@peopleflow.demo",
            "joining_date": date(2024, 1, 10),
            "skills": ["TypeScript", "FastAPI", "Code Review"],
        },
        {
            "email": "teamlead2@peopleflow.demo",
            "full_name": "Sneha Gupta",
            "role_code": "team_leader",
            "dept_code": "OPERATIONS",
            "team_code": "TEAM_OPS_DELIVERY",
            "code": "PF-1011",
            "designation": "Operations Team Leader",
            "manager_email": "opsmanager@peopleflow.demo",
            "joining_date": date(2024, 4, 15),
            "skills": ["Operations Coordination", "Analytics"],
        },
        {
            "email": "itsupport@peopleflow.demo",
            "full_name": "Karthik Subramanian",
            "role_code": "it_support",
            "dept_code": "IT",
            "team_code": "TEAM_IT_OPS",
            "code": "PF-1005",
            "designation": "Senior IT Support Engineer",
            "manager_email": "manager@peopleflow.demo",
            "joining_date": date(2024, 5, 20),
            "skills": ["SSO", "MDM", "Hardware Provisioning"],
        },
        {
            "email": "admin@peopleflow.demo",
            "full_name": "Meera Joshi",
            "role_code": "admin_staff",
            "dept_code": "ADMIN",
            "team_code": None,
            "code": "PF-1006",
            "designation": "Workplace & Facilities Coordinator",
            "manager_email": "hrmanager@peopleflow.demo",
            "joining_date": date(2024, 3, 18),
            "skills": ["Facilities", "Access Badges", "Safety"],
        },
        {
            "email": "finance@peopleflow.demo",
            "full_name": "Siddharth Verma",
            "role_code": "finance_payroll",
            "dept_code": "PAYROLL",
            "team_code": None,
            "code": "PF-1007",
            "designation": "Lead Payroll & Finance Specialist",
            "manager_email": "superadmin@peopleflow.demo",
            "joining_date": date(2023, 9, 5),
            "skills": ["Payroll", "Tax Compliance", "Reimbursements"],
        },
        {
            "email": "ldstaff@peopleflow.demo",
            "full_name": "Kavya Krishnan",
            "role_code": "ld_staff",
            "dept_code": "LD",
            "team_code": None,
            "code": "PF-1012",
            "designation": "Learning & Development Specialist",
            "manager_email": "hrmanager@peopleflow.demo",
            "joining_date": date(2024, 7, 1),
            "skills": ["Instructional Design", "LMS", "Onboarding Training"],
        },
        {
            "email": "employee@peopleflow.demo",
            "full_name": "Aarav Sharma",
            "role_code": "employee",
            "dept_code": "IT",
            "team_code": "TEAM_PLATFORM",
            "code": "PF-1008",
            "designation": "Software Engineer",
            "manager_email": "manager@peopleflow.demo",
            "joining_date": date(2025, 8, 1),
            "skills": ["React", "Python", "PostgreSQL"],
        },
        {
            "email": "employee2@peopleflow.demo",
            "full_name": "Diya Menon",
            "role_code": "employee",
            "dept_code": "OPERATIONS",
            "team_code": "TEAM_OPS_DELIVERY",
            "code": "PF-1013",
            "designation": "Operations Analyst",
            "manager_email": "opsmanager@peopleflow.demo",
            "joining_date": date(2026, 12, 1),
            "skills": ["Data Analysis", "SQL", "Reporting"],
        },
        {
            "email": "employee3@peopleflow.demo",
            "full_name": "Kabir Patel",
            "role_code": "employee",
            "dept_code": "SALES",
            "team_code": None,
            "code": "PF-1014",
            "designation": "Account Executive",
            "manager_email": "opsmanager@peopleflow.demo",
            "joining_date": date(2025, 11, 15),
            "skills": ["Enterprise Sales", "CRM", "Presentations"],
        },
    ]

    emp_by_email: Dict[str, Employee] = {}
    user_by_email: Dict[str, User] = {}
    pw_hash = hash_password(DEMO_PASSWORD)

    for acc in demo_accounts:
        user = db.query(User).filter(User.email == acc["email"]).first()
        if not user:
            user = User(
                email=acc["email"],
                password_hash=pw_hash,
                full_name=acc["full_name"],
                role_id=role_map[acc["role_code"]].id,
                is_active=True,
            )
            db.add(user)
            db.flush()
        user_by_email[acc["email"]] = user

        emp = db.query(Employee).filter(Employee.user_id == user.id).first()
        if not emp:
            emp = Employee(
                user_id=user.id,
                employee_code=acc["code"],
                full_name=acc["full_name"],
                email=acc["email"],
                department_id=dept_map[acc["dept_code"]].id,
                team_id=team_map[acc["team_code"]].id if acc["team_code"] else None,
                designation=acc["designation"],
                joining_date=acc["joining_date"],
                employment_status="active",
                location="Bengaluru HQ",
                phone="+91-98000-0" + acc["code"][-4:],
                skills=acc["skills"],
                bank_account_last4=acc["code"][-4:],
                tax_identifier_masked="ABCDE****F",
            )
            db.add(emp)
            db.flush()
        emp_by_email[acc["email"]] = emp

    for acc in demo_accounts:
        if acc["manager_email"]:
            emp_by_email[acc["email"]].manager_id = emp_by_email[acc["manager_email"]].id

    dept_map["HR"].head_employee_id = emp_by_email["hrmanager@peopleflow.demo"].id
    dept_map["IT"].head_employee_id = emp_by_email["itsupport@peopleflow.demo"].id
    dept_map["ADMIN"].head_employee_id = emp_by_email["admin@peopleflow.demo"].id
    dept_map["FINANCE"].head_employee_id = emp_by_email["finance@peopleflow.demo"].id
    dept_map["PAYROLL"].head_employee_id = emp_by_email["finance@peopleflow.demo"].id
    dept_map["LD"].head_employee_id = emp_by_email["ldstaff@peopleflow.demo"].id
    dept_map["OPERATIONS"].head_employee_id = emp_by_email["opsmanager@peopleflow.demo"].id
    dept_map["SALES"].head_employee_id = emp_by_email["opsmanager@peopleflow.demo"].id
    dept_map["MARKETING"].head_employee_id = emp_by_email["opsmanager@peopleflow.demo"].id

    team_map["TEAM_PLATFORM"].leader_employee_id = emp_by_email["teamlead1@peopleflow.demo"].id
    team_map["TEAM_OPS_DELIVERY"].leader_employee_id = emp_by_email["teamlead2@peopleflow.demo"].id

    # 6. Configurable Approval Workflows
    workflow_defs = [
        ("WF_HARDWARE", "IT Hardware Request Approval", "Hardware Request", "IT", [("Manager Approval", "reporting_manager", None, 24)]),
        ("WF_SOFTWARE", "Software Access Provisioning Approval", "Software Access", "IT", [("Manager Approval", "reporting_manager", None, 24)]),
        ("WF_REIMBURSEMENT", "Expense Reimbursement Approval", "Reimbursement Request", "FINANCE", [("Reporting Manager Review", "reporting_manager", None, 24), ("Finance Verification", "role", "finance_payroll", 48)]),
        ("WF_LEAVE", "Employee Leave Request Approval", "Leave Request", "HR", [("Reporting Manager Approval", "reporting_manager", None, 24)]),
        ("WF_WFH", "Work From Home Approval", "Work From Home Request", "HR", [("Reporting Manager Approval", "reporting_manager", None, 24)]),
        ("WF_DOCUMENTS", "Employee Official Document Request", "Employee Document Request", "HR", [("HR Manager Approval", "role", "hr_manager", 48)]),
    ]
    for code, name, cat, dcode, steps in workflow_defs:
        wf = db.query(Workflow).filter(Workflow.code == code).first()
        if not wf:
            wf = Workflow(
                code=code,
                name=name,
                request_category=cat,
                department_code=dcode,
                description=f"Automated approval workflow for {cat}",
                requires_approval=True,
                escalation_hours=48,
                reminder_hours=24,
            )
            db.add(wf)
            db.flush()
            for idx, (sname, atype, arole, sla) in enumerate(steps, start=1):
                db.add(
                    WorkflowStep(
                        workflow_id=wf.id,
                        step_order=idx,
                        step_name=sname,
                        approver_type=atype,
                        approver_role_code=arole,
                        sla_hours=sla,
                        allow_ai_auto_approve=False,
                    )
                )

    # 7. Approved & Published Company Policies
    hr_mgr_user = user_by_email["hrmanager@peopleflow.demo"]
    now = datetime.now(timezone.utc)
    policy_defs = [
        (
            "POL-LEAVE-2026",
            "Annual & Sick Leave Policy",
            "Leave Policy",
            "HR",
            "# Annual Leave Entitlement\nFull-time employees are entitled to 18 days of Annual Leave per calendar year, accrued at 1.5 days per month. Unused Annual Leave up to 10 days may carry forward.\n\n# Sick & Casual Leave\nEmployees receive 10 days of Sick Leave and 6 days of Casual Leave per year. Medical documentation is required for sick leave exceeding 3 consecutive business days.\n\n# Leave Approval Process\nAll planned leave requests must be submitted in PeopleFlow at least 3 business days in advance and require reporting manager approval.",
        ),
        (
            "POL-WFH-2026",
            "Hybrid & Work From Home Policy",
            "Work From Home",
            "HR",
            "# Hybrid Work Guidelines\nEmployees in eligible roles may work from home up to 2 days per week with prior approval from their reporting manager.\n\n# Remote Work Security\nEmployees working remotely must use company-managed laptops, connect over approved VPN for internal systems, and keep confidential documents off personal devices.",
        ),
        (
            "POL-EXPENSE-2026",
            "Expense & Reimbursement Policy",
            "Reimbursement",
            "Finance",
            "# Eligible Business Expenses\nApproved client travel, lodging, internet allowance (up to INR 1,500/month), and pre-approved conference fees are eligible for reimbursement.\n\n# Approval Chain\nReimbursements require reporting manager approval followed by Finance verification. Travel expenses above INR 25,000 require prior Department Manager sign-off.",
        ),
        (
            "POL-IT-2026",
            "IT Hardware & Software Access Policy",
            "IT Policy",
            "IT",
            "# Laptop & Hardware Requests\nStandard developer laptops are refreshed every 36 months. New project hardware or monitor requests require reporting manager approval before IT fulfillment.\n\n# Software License Provisioning\nPaid SaaS tools (Figma, Jira, GitHub Copilot, Adobe Creative Cloud) require manager approval and security review prior to provisioning.",
        ),
        (
            "POL-PAYROLL-2026",
            "Payroll Schedule & Payslip Policy",
            "Payroll",
            "Payroll",
            "# Monthly Salary Credit Schedule\nPayroll cutoff occurs on the 22nd of each month. Salaries are credited on the last working business day of the month.",
        ),
    ]
    for pcode, title, cat, owner, body in policy_defs:
        pol = db.query(Policy).filter(Policy.code == pcode).first()
        if not pol:
            pol = Policy(code=pcode, title=title, category=cat, department_owner=owner)
            db.add(pol)
            db.flush()
            ver = PolicyVersion(
                policy_id=pol.id,
                version_number=1,
                file_name=f"{pcode.lower()}.md",
                file_type="markdown",
                extracted_text=body,
                approval_status="Approved",
                is_published=True,
                uploaded_by_user_id=hr_mgr_user.id,
                approved_by_user_id=hr_mgr_user.id,
                published_at=now,
            )
            db.add(ver)
            db.flush()
            index_policy_version(db, ver)
            pol.current_version_id = ver.id

    # 8. Holidays & Leave Balances
    holidays = [
        ("New Year's Day", date(2026, 1, 1)),
        ("Republic Day", date(2026, 1, 26)),
        ("Independence Day", date(2026, 8, 15)),
        ("Gandhi Jayanti", date(2026, 10, 2)),
        ("Diwali", date(2026, 11, 8)),
        ("Christmas Day", date(2026, 12, 25)),
    ]
    for hname, hdate in holidays:
        if not db.query(HolidayCalendar).filter(HolidayCalendar.holiday_date == hdate).first():
            db.add(HolidayCalendar(name=hname, holiday_date=hdate, location="All"))

    for emp in emp_by_email.values():
        for ltype, alloc in [("Annual", 18.0), ("Sick", 10.0), ("Casual", 6.0)]:
            if not db.query(LeaveBalance).filter(
                LeaveBalance.employee_id == emp.id,
                LeaveBalance.leave_type == ltype,
                LeaveBalance.year == 2026,
            ).first():
                db.add(
                    LeaveBalance(
                        employee_id=emp.id,
                        leave_type=ltype,
                        year=2026,
                        allocated_days=alloc,
                        used_days=2.0 if ltype == "Annual" else 0.0,
                        pending_days=0.0,
                    )
                )

    # 9. Synthetic Payroll Calendar & Payslips
    cal_periods = [
        ("2026-10", date(2026, 10, 22), date(2026, 10, 30), "Completed"),
        ("2026-11", date(2026, 11, 22), date(2026, 11, 30), "Completed"),
        ("2026-12", date(2026, 12, 22), date(2026, 12, 31), "Scheduled"),
    ]
    for period, cutoff, credit, st in cal_periods:
        if not db.query(PayrollCalendarEvent).filter(PayrollCalendarEvent.pay_period == period).first():
            db.add(PayrollCalendarEvent(pay_period=period, cutoff_date=cutoff, salary_credit_date=credit, status=st, notes="Synthetic demonstration payroll calendar"))

    for idx, emp in enumerate(emp_by_email.values()):
        base = 70000.0 + (idx * 9000.0)
        hra = round(base * 0.4, 2)
        allowances = 12000.0
        gross = round(base + hra + allowances, 2)
        tax = round(gross * 0.12, 2)
        pf = 3600.0
        net = round(gross - tax - pf, 2)
        for period, pdate in [("2026-10", date(2026, 10, 30)), ("2026-11", date(2026, 11, 30))]:
            if not db.query(PayrollRecord).filter(PayrollRecord.employee_id == emp.id, PayrollRecord.pay_period == period).first():
                db.add(
                    PayrollRecord(
                        employee_id=emp.id,
                        pay_period=period,
                        pay_date=pdate,
                        currency="INR",
                        basic_pay=base,
                        hra=hra,
                        allowances=allowances,
                        gross_pay=gross,
                        tax_deduction=tax,
                        provident_fund=pf,
                        other_deductions=0.0,
                        net_pay=net,
                        is_synthetic=True,
                        source_system="Synthetic Demo Payroll",
                    )
                )

    # 10. DSAR Data Sources & Integrations
    dsar_sources = [
        ("HRMS_CORE", "PeopleFlow / Keka HRMS Core", "HRMS", "HR", emp_by_email["hrmanager@peopleflow.demo"].id),
        ("PAYROLL_SYS", "Payroll & Tax Ledger", "Payroll", "Payroll", emp_by_email["finance@peopleflow.demo"].id),
        ("IDP_SSO", "Google Workspace & SSO Identity", "Identity", "IT", emp_by_email["itsupport@peopleflow.demo"].id),
        ("TICKETING", "PeopleFlow Request & Ticket Logs", "Ticketing", "IT", emp_by_email["itsupport@peopleflow.demo"].id),
        ("LMS_TRAINING", "Learning & Compliance Portal", "LMS", "Learning and Development", emp_by_email["ldstaff@peopleflow.demo"].id),
    ]
    for code, name, stype, odept, owner_id in dsar_sources:
        if not db.query(DataSource).filter(DataSource.code == code).first():
            db.add(DataSource(code=code, name=name, system_type=stype, owner_department=odept, owner_employee_id=owner_id, contains_pii=True, description=f"Contains employee records under {odept} stewardship."))

    integrations = [
        ("keka_hrms", "Keka HRMS", "HRMS", "keka"),
        ("google_sheets", "Google Sheets Tracker", "Productivity", "google_sheets"),
        ("google_apps_script", "Google Apps Script Automation", "Productivity", "google_apps_script"),
        ("smtp_email", "Email Notification Gateway", "Email", "smtp"),
        ("mcp_gateway", "MCP Approved Actions Gateway", "MCP", "mcp"),
    ]
    for code, name, cat, atype in integrations:
        if not db.query(Integration).filter(Integration.code == code).first():
            db.add(Integration(code=code, name=name, category=cat, adapter_type=atype, mode="mock", is_enabled=True, connection_status="mock_ready"))

    # 11. Sample Onboarding Record
    create_onboarding_for_employee(
        db,
        employee=emp_by_email["employee@peopleflow.demo"],
        initiated_by=user_by_email["hradmin@peopleflow.demo"],
        offer_reference="OFFER-PF-1008",
        notes="Sample initial onboarding workflow for demonstration.",
    )

    # 12. Sample Work Tasks across statuses (Not Started, In Progress, Blocked, Submitted for Review, Completed)
    if db.query(Task).count() == 0:
        today = date.today()
        aarav = emp_by_email["employee@peopleflow.demo"]
        diya = emp_by_email["employee2@peopleflow.demo"]
        kabir = emp_by_email["employee3@peopleflow.demo"]
        rohan = emp_by_email["manager@peopleflow.demo"]
        nandini = emp_by_email["opsmanager@peopleflow.demo"]
        priya = emp_by_email["hradmin@peopleflow.demo"]

        sample_tasks = [
            Task(
                task_number="TSK-2026-1001",
                title="Implement SSO Token Refresh Guard",
                description="Add automated refresh retry and telemetry logging for internal OAuth sessions.",
                instructions="Include unit tests and verify zero regression on RBAC middleware.",
                department_id=dept_map["IT"].id,
                team_id=team_map["TEAM_PLATFORM"].id,
                assigned_to_employee_id=aarav.id,
                assigned_by_manager_id=rohan.id,
                priority="High",
                status="In Progress",
                progress_percent=60,
                start_date=today - timedelta(days=4),
                due_date=today + timedelta(days=3),
                estimated_hours=12.0,
                approval_required=True,
                related_project="Identity Hardening Q4",
                subtasks_json=[
                    {"id": "1", "title": "Add token expiry hook", "done": True},
                    {"id": "2", "title": "Write integration tests", "done": False},
                ],
            ),
            Task(
                task_number="TSK-2026-1002",
                title="Audit Laptop Inventory & Warranty Schedule",
                description="Reconcile IT hardware asset sheet with active engineering headcount.",
                instructions="Flag devices older than 36 months for Q1 refresh.",
                department_id=dept_map["IT"].id,
                team_id=team_map["TEAM_PLATFORM"].id,
                assigned_to_employee_id=aarav.id,
                assigned_by_manager_id=rohan.id,
                priority="Medium",
                status="Submitted for Review",
                progress_percent=100,
                start_date=today - timedelta(days=6),
                due_date=today + timedelta(days=1),
                estimated_hours=6.0,
                approval_required=True,
                related_project="IT Asset Audit",
                submitted_at=now - timedelta(hours=3),
            ),
            Task(
                task_number="TSK-2026-1003",
                title="Integrate Finance Expense CSV Export",
                description="Generate monthly department reimbursement reconciliation export.",
                instructions="Wait for Finance cost-center mapping sign-off.",
                department_id=dept_map["OPERATIONS"].id,
                team_id=team_map["TEAM_OPS_DELIVERY"].id,
                assigned_to_employee_id=diya.id,
                assigned_by_manager_id=nandini.id,
                priority="Critical",
                status="Blocked",
                progress_percent=40,
                start_date=today - timedelta(days=5),
                due_date=today - timedelta(days=1),
                estimated_hours=8.0,
                approval_required=True,
                related_project="Finance Ops Automation",
                blocker_reason="Waiting on Finance cost-center codes for Q4 regional offices.",
            ),
            Task(
                task_number="TSK-2026-1004",
                title="Complete Q4 Enterprise Pipeline SLA Report",
                description="Prepare weekly deal desk SLA metrics for executive review.",
                department_id=dept_map["SALES"].id,
                assigned_to_employee_id=kabir.id,
                assigned_by_manager_id=nandini.id,
                priority="Medium",
                status="Completed",
                progress_percent=100,
                start_date=today - timedelta(days=8),
                due_date=today - timedelta(days=2),
                estimated_hours=5.0,
                approval_required=True,
                related_project="Revenue Ops",
                submitted_at=now - timedelta(days=2),
                completed_at=now - timedelta(days=1),
            ),
            Task(
                task_number="TSK-2026-1005",
                title="Update Annual Policy Acknowledgement Tracker",
                description="Verify all Q4 joiners acknowledged the Code of Conduct and Leave Policy.",
                department_id=dept_map["HR"].id,
                team_id=team_map["TEAM_PEOPLE_OPS"].id,
                assigned_to_employee_id=aarav.id,
                assigned_by_manager_id=priya.id,
                priority="Low",
                status="Not Started",
                progress_percent=0,
                start_date=today,
                due_date=today + timedelta(days=7),
                estimated_hours=3.0,
                approval_required=False,
                related_project="HR Compliance",
            ),
        ]
        for st in sample_tasks:
            db.add(st)
            db.flush()
            db.add(
                TaskUpdate(
                    task_id=st.id,
                    updated_by_user_id=st.assigned_by.user_id,
                    previous_status="Not Started",
                    new_status=st.status,
                    progress_percent=st.progress_percent,
                    notes=f"Seeded task state: {st.status}",
                    blocker_reason=st.blocker_reason,
                )
            )
            if st.status == "Completed":
                db.add(
                    TaskApproval(
                        task_id=st.id,
                        requester_employee_id=st.assigned_to_employee_id,
                        reviewer_employee_id=st.assigned_by_manager_id,
                        decision="Approved",
                        comments="Clean SLA analysis delivered ahead of executive sync.",
                        decided_at=st.completed_at or now,
                    )
                )

    # 13. Sample Requests & Tickets (including recurring SSO/Email issue cluster for ProblemRadar!)
    if db.query(EmployeeRequest).count() == 0:
        it_dept = dept_map["IT"]
        hr_dept = dept_map["HR"]
        seed_reqs = [
            ("REQ-2026-SEED01", "TCK-2026-SEED01", emp_by_email["employee@peopleflow.demo"], it_dept, "Access & Account Issue", "High", False, "Assigned", "SSO login fails with MFA timeout on work email", "I cannot access my company email because SSO login keeps failing with MFA timeout."),
            ("REQ-2026-SEED02", "TCK-2026-SEED02", emp_by_email["employee2@peopleflow.demo"], it_dept, "Access & Account Issue", "High", False, "In Progress", "Company email SSO login error after password reset", "Cannot access my company email since morning; SSO portal shows token error."),
            ("REQ-2026-SEED03", "TCK-2026-SEED03", emp_by_email["employee3@peopleflow.demo"], it_dept, "Access & Account Issue", "Urgent", False, "Assigned", "Locked out of SSO company email on mobile and desktop", "My company email SSO login is failing repeatedly on Outlook."),
            ("REQ-2026-SEED04", "TCK-2026-SEED04", emp_by_email["employee@peopleflow.demo"], hr_dept, "HR Policy & General Inquiry", "Normal", False, "Resolved", "Clarification on Annual Leave carry-forward", "How many annual leaves can carry forward into 2027?"),
        ]
        for rnum, tnum, emp, dept, cat, prio, req_app, st, title, msg in seed_reqs:
            req = EmployeeRequest(
                request_number=rnum,
                employee_id=emp.id,
                raw_message=msg,
                title=title,
                department_id=dept.id,
                category=cat,
                priority=prio,
                requires_approval=req_app,
                status=st,
                ai_classified_department=dept.name,
                ai_classified_category=cat,
                ai_confidence=0.92,
                ai_reason="Classified from historical operational sample",
                ai_provider_used="deterministic",
            )
            db.add(req)
            db.flush()
            db.add(
                Ticket(
                    ticket_number=tnum,
                    request_id=req.id,
                    employee_id=emp.id,
                    department_id=dept.id,
                    assigned_to_employee_id=dept.head_employee_id,
                    title=title,
                    description=msg,
                    category=cat,
                    priority=prio,
                    status=st,
                    due_at=now + timedelta(hours=dept.sla_hours),
                    resolved_at=now - timedelta(hours=4) if st == "Resolved" else None,
                )
            )

    # 14. Sample Employee Goals, Reviews & Developmental Feedback
    if db.query(EmployeeGoal).count() == 0:
        aarav = emp_by_email["employee@peopleflow.demo"]
        rohan = emp_by_email["manager@peopleflow.demo"]
        g1 = EmployeeGoal(
            employee_id=aarav.id,
            manager_employee_id=rohan.id,
            title="Deliver Identity & SSO Reliability Enhancements",
            description="Improve authentication reliability, reduce MFA support escalations, and document runbooks.",
            category="Feature Delivery & Reliability",
            target_metric="99.9% auth success rate & zero critical regressions",
            progress_percent=75,
            due_date=date(2026, 12, 31),
            status="On Track",
            self_assessment="Completed token guard design; finalizing automated edge-case tests.",
            training_module="Secure OAuth2 & Enterprise RBAC Patterns",
            training_progress_percent=80,
        )
        g2 = EmployeeGoal(
            employee_id=emp_by_email["itsupport@peopleflow.demo"].id,
            manager_employee_id=rohan.id,
            title="Maintain < 4h First-Response SLA for IT Access Tickets",
            description="Triage SSO, VPN, and laptop provisioning queues while capturing root-cause KB articles.",
            category="Resolution Quality & SLA Adherence",
            target_metric="95% SLA adherence across IT queue",
            progress_percent=88,
            due_date=date(2026, 12, 31),
            status="On Track",
            training_module="ITIL Incident & Root-Cause Triage",
            training_progress_percent=100,
        )
        db.add_all([g1, g2])
        db.flush()
        db.add(
            PerformanceFeedback(
                employee_id=aarav.id,
                author_employee_id=rohan.id,
                goal_id=g1.id,
                feedback_type="Praise",
                comment="Strong architecture clarity on the RBAC middleware and proactive communication during sprint review.",
            )
        )
        db.add(
            PerformanceReview(
                employee_id=aarav.id,
                reviewer_employee_id=rohan.id,
                review_period="2026-Q4",
                quality_rating=4,
                self_assessment="Delivered core workflow integrations and resolved key onboarding automation bugs.",
                manager_summary="Consistent engineering quality and cross-team collaboration.",
                development_plan="Lead Q1 observability & PostgreSQL query tuning workshop.",
                status="Submitted",
            )
        )

    db.commit()
    return {
        "roles": len(role_map),
        "departments": len(dept_map),
        "teams": len(team_map),
        "employees": len(emp_by_email),
        "policies": len(policy_defs),
    }
