"""Employee onboarding workflow tracking and task completion endpoints."""

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_current_user,
    get_user_permissions,
    require_permissions,
)
from app.core.database import get_db, transactional_session
from app.core.exceptions import ForbiddenError, NotFoundError
from app.core.permissions import ROLE_DEPARTMENT_SCOPE
from app.models.auth import Employee, User
from app.models.onboarding import OnboardingRecord, OnboardingTask
from app.schemas.operations import (
    OnboardingRecordOut,
    OnboardingTaskOut,
    OnboardingTaskUpdate,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification
from app.services.onboarding_service import create_onboarding_for_employee

router = APIRouter(prefix="/onboarding", tags=["Onboarding"])


def _serialize_record(record: OnboardingRecord) -> OnboardingRecordOut:
    tasks = record.tasks or []
    completed = sum(1 for t in tasks if t.status == "Completed")
    total = len(tasks)
    progress = round((completed / total) * 100.0, 1) if total > 0 else 0.0
    emp = record.employee

    return OnboardingRecordOut(
        id=record.id,
        employee_id=record.employee_id,
        employee_name=emp.full_name if emp else "Employee",
        employee_code=emp.employee_code if emp else "",
        department_name=emp.department.name if emp and emp.department else None,
        designation=emp.designation if emp else "",
        joining_date=record.joining_date,
        status=record.status,
        offer_reference=record.offer_reference,
        progress_percent=progress,
        total_tasks=total,
        completed_tasks=completed,
        tasks=[
            OnboardingTaskOut(
                id=t.id,
                onboarding_record_id=t.onboarding_record_id,
                phase=t.phase,
                title=t.title,
                description=t.description,
                owner_department=t.owner_department,
                assigned_to_employee_id=t.assigned_to_employee_id,
                assigned_to_name=t.assigned_to.full_name if t.assigned_to else None,
                due_date=t.due_date,
                status=t.status,
                provisioning_requires_approval=t.provisioning_requires_approval,
                completed_at=t.completed_at,
                completion_notes=t.completion_notes,
            )
            for t in tasks
        ],
    )


@router.get("", response_model=List[OnboardingRecordOut])
def list_onboarding_records(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List onboarding records visible to HR/IT/Admin/Manager or the employee's own record."""
    perms = get_user_permissions(current_user)
    query = db.query(OnboardingRecord)
    if "onboarding:read_all" not in perms:
        if not current_user.employee:
            return []
        query = query.filter(OnboardingRecord.employee_id == current_user.employee.id)

    records = query.order_by(OnboardingRecord.created_at.desc()).all()
    return [_serialize_record(r) for r in records]


@router.post("/employees/{employee_id}", response_model=OnboardingRecordOut)
def trigger_employee_onboarding(
    request: Request,
    employee_id: int,
    current_user: User = Depends(require_permissions("onboarding:manage")),
    db: Session = Depends(get_db),
):
    """Manually trigger automated onboarding tasks for an existing employee."""
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise NotFoundError("Employee")

    with transactional_session(db):
        record = create_onboarding_for_employee(db, employee=emp, initiated_by=current_user)
    db.refresh(record)
    return _serialize_record(record)


@router.patch("/tasks/{task_id}", response_model=OnboardingTaskOut)
def update_onboarding_task(
    request: Request,
    task_id: int,
    payload: OnboardingTaskUpdate,
    current_user: User = Depends(require_permissions("onboarding:update_tasks")),
    db: Session = Depends(get_db),
):
    """Update an onboarding checklist task status with department authorization checks."""
    task = db.query(OnboardingTask).filter(OnboardingTask.id == task_id).first()
    if not task:
        raise NotFoundError("Onboarding Task")

    perms = get_user_permissions(current_user)
    role_code = current_user.role.code if current_user.role else ""
    if "onboarding:manage" not in perms and "roles:manage" not in perms:
        allowed_depts = set(ROLE_DEPARTMENT_SCOPE.get(role_code, []))
        is_assigned = current_user.employee is not None and task.assigned_to_employee_id == current_user.employee.id
        if task.owner_department not in allowed_depts and not is_assigned:
            raise ForbiddenError("You can only update onboarding tasks owned by your department or assigned to you.")

    now = datetime.now(timezone.utc)
    with transactional_session(db):
        task.status = payload.status
        if payload.completion_notes is not None:
            task.completion_notes = payload.completion_notes
        if payload.assigned_to_employee_id is not None:
            task.assigned_to_employee_id = payload.assigned_to_employee_id
        task.completed_at = now if payload.status == "Completed" else None

        record = task.onboarding_record
        if record and all(t.status == "Completed" for t in record.tasks):
            record.status = "Completed"
            record.completed_at = now
            if record.employee:
                create_notification(
                    db,
                    user_id=record.employee.user_id,
                    event_type="onboarding",
                    title="Onboarding completed",
                    message="All onboarding checklist items have been completed.",
                    entity_type="onboarding",
                    entity_id=record.id,
                )
        elif record:
            record.status = "In Progress"
            record.completed_at = None

        record_audit_event(
            db,
            action="onboarding.task_updated",
            entity_type="onboarding_task",
            entity_id=task.id,
            summary=f"Updated onboarding task '{task.title}' to {task.status}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(task)
    return OnboardingTaskOut(
        id=task.id,
        onboarding_record_id=task.onboarding_record_id,
        phase=task.phase,
        title=task.title,
        description=task.description,
        owner_department=task.owner_department,
        assigned_to_employee_id=task.assigned_to_employee_id,
        assigned_to_name=task.assigned_to.full_name if task.assigned_to else None,
        due_date=task.due_date,
        status=task.status,
        provisioning_requires_approval=task.provisioning_requires_approval,
        completed_at=task.completed_at,
        completion_notes=task.completion_notes,
    )
