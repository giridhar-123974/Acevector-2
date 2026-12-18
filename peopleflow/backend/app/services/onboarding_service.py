"""Automated multi-department employee onboarding workflow generator."""

from datetime import timedelta
from typing import Dict, List, Optional
from sqlalchemy.orm import Session

from app.models.auth import Department, Employee, User
from app.models.onboarding import OnboardingRecord, OnboardingTask
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification


DEFAULT_ONBOARDING_TEMPLATE: List[Dict] = [
    # Pre-Onboarding
    {
        "phase": "Pre-Onboarding",
        "title": "Collect personal & emergency contact details",
        "description": "Gather verified personal details, tax identifiers, and emergency contact information.",
        "owner_department": "HR",
        "day_offset": -5,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Pre-Onboarding",
        "title": "Verify signed offer letter & compensation metadata",
        "description": "Confirm offer letter reference and employment terms in HRMS.",
        "owner_department": "HR",
        "day_offset": -4,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Pre-Onboarding",
        "title": "Upload identity & educational documents",
        "description": "Employee uploads government ID, prior relieving/experience letters, and degree proof.",
        "owner_department": "HR",
        "day_offset": -3,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Pre-Onboarding",
        "title": "Background & document verification",
        "description": "HR validates submitted documents before Day 1.",
        "owner_department": "HR",
        "day_offset": -2,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Pre-Onboarding",
        "title": "Confirm joining date & Day 1 schedule",
        "description": "Send Day 1 reporting schedule and welcome instructions.",
        "owner_department": "HR",
        "day_offset": -1,
        "provisioning_requires_approval": False,
    },
    # Day 1
    {
        "phase": "Day 1",
        "title": "HR orientation & benefits walkthrough",
        "description": "Complete Day 1 HR onboarding session covering leave, payroll calendar, and benefits.",
        "owner_department": "HR",
        "day_offset": 0,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Day 1",
        "title": "Team & company introduction",
        "description": "Introduce new hire to department peers and reporting manager.",
        "owner_department": "Manager",
        "day_offset": 0,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Day 1",
        "title": "IT equipment & laptop assignment",
        "description": "Allocate laptop, charger, and security token/badge.",
        "owner_department": "IT",
        "day_offset": 0,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Day 1",
        "title": "Company email & workspace provisioning request",
        "description": "Queue role-based workspace email setup; real provisioning requires explicit approval and active integration.",
        "owner_department": "IT",
        "day_offset": 0,
        "provisioning_requires_approval": True,
    },
    {
        "phase": "Day 1",
        "title": "Role-based application access provisioning request",
        "description": "Submit role-based SaaS access approval workflow before granting access.",
        "owner_department": "IT",
        "day_offset": 0,
        "provisioning_requires_approval": True,
    },
    {
        "phase": "Day 1",
        "title": "Workspace desk, ID card & facilities setup",
        "description": "Assign seating bay, physical access card, and office welcome kit.",
        "owner_department": "Admin",
        "day_offset": 0,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Day 1",
        "title": "Authorized payroll & tax profile setup",
        "description": "Configure salary credit profile and tax declaration in Payroll system (requires authorization).",
        "owner_department": "Finance",
        "day_offset": 1,
        "provisioning_requires_approval": True,
    },
    {
        "phase": "Day 1",
        "title": "Company policy acknowledgement",
        "description": "Review and acknowledge Employee Handbook, IT Security Policy, and Leave Policy.",
        "owner_department": "HR",
        "day_offset": 1,
        "provisioning_requires_approval": False,
    },
    # Day 2+
    {
        "phase": "Day 2+",
        "title": "Department induction & architecture overview",
        "description": "Complete team processes, tooling, and domain walkthrough.",
        "owner_department": "Manager",
        "day_offset": 2,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Day 2+",
        "title": "Product training & customer context",
        "description": "Attend core product and operations training.",
        "owner_department": "Training",
        "day_offset": 4,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Day 2+",
        "title": "Compliance & Code of Conduct training",
        "description": "Complete mandatory Code of Conduct, POSH, and data privacy modules.",
        "owner_department": "Training",
        "day_offset": 5,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Day 2+",
        "title": "Onboarding readiness assessments",
        "description": "Complete Week 1 knowledge check assessments.",
        "owner_department": "Training",
        "day_offset": 7,
        "provisioning_requires_approval": False,
    },
    {
        "phase": "Day 2+",
        "title": "30-60-90 day goals & manager check-in",
        "description": "Set initial probation goals and recurring 1:1 cadence with reporting manager.",
        "owner_department": "Manager",
        "day_offset": 10,
        "provisioning_requires_approval": False,
    },
]


def _resolve_default_task_assignee(
    db: Session,
    owner_department: str,
    employee: Employee,
) -> Optional[int]:
    if owner_department == "Manager":
        return employee.manager_id
    dept_code_map = {
        "HR": "HR",
        "IT": "IT",
        "Admin": "ADMIN",
        "Finance": "FINANCE",
        "Training": "LD",
        "L&D": "LD",
    }
    dept_code = dept_code_map.get(owner_department, owner_department)
    dept = db.query(Department).filter(Department.code == dept_code).first()
    if dept and dept.head_employee_id:
        return dept.head_employee_id
    return None


def create_onboarding_for_employee(
    db: Session,
    *,
    employee: Employee,
    initiated_by: User,
    offer_reference: Optional[str] = None,
    notes: Optional[str] = None,
) -> OnboardingRecord:
    """Create an onboarding record and auto-assign tasks across HR, IT, Admin, Training, and Manager."""
    existing = db.query(OnboardingRecord).filter(OnboardingRecord.employee_id == employee.id).first()
    if existing:
        return existing

    record = OnboardingRecord(
        employee_id=employee.id,
        initiated_by_user_id=initiated_by.id,
        joining_date=employee.joining_date,
        status="In Progress",
        offer_reference=offer_reference or f"OFFER-{employee.employee_code}",
        notes=notes,
    )
    db.add(record)
    db.flush()

    notified_assignees = set()
    for item in DEFAULT_ONBOARDING_TEMPLATE:
        assignee_id = _resolve_default_task_assignee(db, item["owner_department"], employee)
        task = OnboardingTask(
            onboarding_record_id=record.id,
            phase=item["phase"],
            title=item["title"],
            description=item["description"],
            owner_department=item["owner_department"],
            assigned_to_employee_id=assignee_id,
            due_date=employee.joining_date + timedelta(days=item["day_offset"]),
            status="Pending",
            provisioning_requires_approval=item["provisioning_requires_approval"],
        )
        db.add(task)
        if assignee_id and assignee_id not in notified_assignees:
            assignee = db.query(Employee).filter(Employee.id == assignee_id).first()
            if assignee:
                create_notification(
                    db,
                    user_id=assignee.user_id,
                    event_type="onboarding",
                    title=f"New onboarding tasks for {employee.full_name}",
                    message=(
                        f"{employee.full_name} ({employee.designation}) joins on {employee.joining_date}. "
                        f"Onboarding tasks have been assigned to {item['owner_department']}."
                    ),
                    entity_type="onboarding",
                    entity_id=record.id,
                )
                notified_assignees.add(assignee_id)

    create_notification(
        db,
        user_id=employee.user_id,
        event_type="onboarding",
        title="Welcome to PeopleFlow Onboarding",
        message=f"Your onboarding plan for joining on {employee.joining_date} has been created.",
        entity_type="onboarding",
        entity_id=record.id,
    )

    record_audit_event(
        db,
        action="onboarding.created",
        entity_type="onboarding_record",
        entity_id=record.id,
        summary=f"Generated {len(DEFAULT_ONBOARDING_TEMPLATE)} onboarding tasks for {employee.full_name}",
        actor=initiated_by,
        details={"employee_id": employee.id, "joining_date": str(employee.joining_date)},
    )
    return record
