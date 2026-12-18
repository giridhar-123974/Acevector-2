"""Employee directory, profile management, and onboarding-triggered creation endpoints."""

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_current_user,
    get_user_permissions,
    require_permissions,
)
from app.core.database import get_db, transactional_session
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.core.security import hash_password
from app.models.auth import Department, Employee, Role, Team, User
from app.models.leave import LeaveBalance
from app.models.operations import AuditLog
from app.models.performance import EmployeeGoal, PerformanceFeedback
from app.models.requests import EmployeeRequest
from app.models.tasks import Task
from app.schemas.auth import (
    EmployeeCreate,
    EmployeeDetailOut,
    EmployeeSummaryOut,
    EmployeeUpdate,
)
from app.services.audit_service import record_audit_event
from app.services.employee_service import serialize_employee_detail, serialize_employee_summary
from app.services.onboarding_service import create_onboarding_for_employee

router = APIRouter(prefix="/employees", tags=["Employees"])


@router.get("", response_model=List[EmployeeSummaryOut])
def list_employees(
    department_id: Optional[int] = Query(default=None),
    role_code: Optional[str] = Query(default=None),
    employment_status: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    _current_user: User = Depends(require_permissions("employees:read_directory")),
    db: Session = Depends(get_db),
):
    """List employee directory summaries without exposing sensitive payroll/bank details."""
    query = db.query(Employee).filter(Employee.deleted_at.is_(None))
    if department_id is not None:
        query = query.filter(Employee.department_id == department_id)
    if employment_status:
        query = query.filter(Employee.employment_status == employment_status)
    if role_code:
        query = query.join(User, Employee.user_id == User.id).join(Role, User.role_id == Role.id).filter(Role.code == role_code)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            (Employee.full_name.ilike(pattern))
            | (Employee.email.ilike(pattern))
            | (Employee.employee_code.ilike(pattern))
            | (Employee.designation.ilike(pattern))
        )
    employees = query.order_by(Employee.id.asc()).offset(skip).limit(limit).all()
    return [serialize_employee_summary(e) for e in employees]


@router.get("/{employee_id}", response_model=EmployeeDetailOut)
def get_employee(
    employee_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve an employee profile; confidential fields require owner or HR/Admin authorization."""
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise NotFoundError("Employee")
    perms = get_user_permissions(current_user)
    is_owner = current_user.id == emp.user_id
    is_manager = current_user.employee is not None and emp.manager_id == current_user.employee.id
    if not (is_owner or is_manager or "employees:read_sensitive" in perms or "employees:read_directory" in perms):
        raise ForbiddenError("You are not authorized to view this employee profile.")
    return serialize_employee_detail(emp, current_user, perms)


@router.post("", response_model=EmployeeDetailOut, status_code=status.HTTP_201_CREATED)
def create_employee(
    request: Request,
    payload: EmployeeCreate,
    current_user: User = Depends(require_permissions("employees:manage")),
    db: Session = Depends(get_db),
):
    """Create a new employee account, default leave balances, and optional automated onboarding workflow."""
    email_lower = payload.email.lower()
    if db.query(User).filter(User.email == email_lower).first():
        raise ConflictError("An account with this email already exists.")

    role = db.query(Role).filter(Role.code == payload.role_code).first()
    if not role:
        raise NotFoundError("Role")

    dept = db.query(Department).filter(Department.id == payload.department_id).first()
    if not dept:
        raise NotFoundError("Department")

    if payload.manager_id is not None:
        mgr = db.query(Employee).filter(Employee.id == payload.manager_id).first()
        if not mgr:
            raise NotFoundError("Reporting Manager")

    with transactional_session(db):
        user = User(
            email=email_lower,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name,
            role_id=role.id,
            is_active=True,
        )
        db.add(user)
        db.flush()

        emp_code = payload.employee_code or f"PF-{1000 + user.id}"
        if db.query(Employee).filter(Employee.employee_code == emp_code).first():
            emp_code = f"PF-{1000 + user.id}-{user.id}"

        emp = Employee(
            user_id=user.id,
            employee_code=emp_code,
            full_name=payload.full_name,
            email=email_lower,
            department_id=dept.id,
            team_id=payload.team_id,
            designation=payload.designation,
            manager_id=payload.manager_id,
            joining_date=payload.joining_date,
            employment_status=payload.employment_status,
            location=payload.location,
            phone=payload.phone,
            skills=payload.skills,
        )
        db.add(emp)
        db.flush()

        year = payload.joining_date.year
        default_allocations = {"Annual": 18.0, "Sick": 10.0, "Casual": 6.0}
        for leave_type, days in default_allocations.items():
            db.add(
                LeaveBalance(
                    employee_id=emp.id,
                    leave_type=leave_type,
                    year=year,
                    allocated_days=days,
                    used_days=0.0,
                    pending_days=0.0,
                )
            )

        record_audit_event(
            db,
            action="employee.created",
            entity_type="employee",
            entity_id=emp.id,
            summary=f"Created employee {emp.full_name} ({emp.employee_code})",
            actor=current_user,
            details={"department": dept.name, "role": role.code},
            ip_address=get_client_ip(request),
        )

        if payload.trigger_onboarding:
            create_onboarding_for_employee(
                db,
                employee=emp,
                initiated_by=current_user,
                offer_reference=payload.offer_reference,
            )

    db.refresh(emp)
    perms = get_user_permissions(current_user)
    return serialize_employee_detail(emp, current_user, perms)


@router.patch("/{employee_id}", response_model=EmployeeDetailOut)
def update_employee(
    request: Request,
    employee_id: int,
    payload: EmployeeUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update employee metadata. Only HR/Super Admin can modify employment status, department, or role."""
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise NotFoundError("Employee")

    perms = get_user_permissions(current_user)
    is_owner = current_user.id == emp.user_id
    can_manage = "employees:manage" in perms
    if not (is_owner or can_manage):
        raise ForbiddenError("You are not authorized to update this employee.")

    restricted_fields = {"department_id", "team_id", "designation", "manager_id", "employment_status", "role_code"}
    provided = payload.model_dump(exclude_unset=True)
    if not can_manage and any(field in restricted_fields for field in provided):
        raise ForbiddenError("Only authorized HR administrators can modify role, department, team, manager, or employment status.")

    with transactional_session(db):
        if "full_name" in provided:
            emp.full_name = provided["full_name"]
            emp.user.full_name = provided["full_name"]
        if "phone" in provided:
            emp.phone = provided["phone"]
        if "location" in provided:
            emp.location = provided["location"]
        if "skills" in provided:
            emp.skills = provided["skills"]
        if "bank_account_last4" in provided:
            emp.bank_account_last4 = provided["bank_account_last4"]
        if can_manage:
            if "department_id" in provided:
                dept = db.query(Department).filter(Department.id == provided["department_id"]).first()
                if not dept:
                    raise NotFoundError("Department")
                emp.department_id = dept.id
            if "team_id" in provided:
                if provided["team_id"] is not None:
                    team = db.query(Team).filter(Team.id == provided["team_id"]).first()
                    if not team:
                        raise NotFoundError("Team")
                emp.team_id = provided["team_id"]
            if "designation" in provided:
                emp.designation = provided["designation"]
            if "manager_id" in provided:
                emp.manager_id = provided["manager_id"]
            if "employment_status" in provided:
                emp.employment_status = provided["employment_status"]
                if provided["employment_status"] in {"inactive", "terminated"}:
                    emp.user.is_active = False
                elif provided["employment_status"] == "active":
                    emp.user.is_active = True
            if "role_code" in provided:
                if "roles:manage" not in perms and provided["role_code"] == "super_admin":
                    raise ForbiddenError("Only Super Admin can assign the super_admin role.")
                role = db.query(Role).filter(Role.code == provided["role_code"]).first()
                if not role:
                    raise NotFoundError("Role")
                emp.user.role_id = role.id

        record_audit_event(
            db,
            action="employee.updated",
            entity_type="employee",
            entity_id=emp.id,
            summary=f"Updated employee {emp.employee_code}",
            actor=current_user,
            details={"updated_fields": sorted(provided.keys())},
            ip_address=get_client_ip(request),
        )

    db.refresh(emp)
    return serialize_employee_detail(emp, current_user, perms)


@router.get("/{employee_id}/activity")
def get_employee_activity_bundle(
    employee_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Authorized view of an employee's tasks, requests, goals, feedback, and activity timeline."""
    emp = db.query(Employee).filter(Employee.id == employee_id).first()
    if not emp:
        raise NotFoundError("Employee")

    perms = get_user_permissions(current_user)
    viewer_emp = current_user.employee
    is_owner = current_user.id == emp.user_id
    is_manager = viewer_emp is not None and emp.manager_id == viewer_emp.id
    is_dept_mgr = (
        viewer_emp is not None
        and "tasks:read_department" in perms
        and viewer_emp.department_id == emp.department_id
    )
    can_view_all = "employees:read_sensitive" in perms or "tasks:read_all" in perms

    if not (is_owner or is_manager or is_dept_mgr or can_view_all):
        raise ForbiddenError("You are not authorized to inspect this employee's activity history.")

    tasks = (
        db.query(Task)
        .filter(Task.assigned_to_employee_id == emp.id, Task.deleted_at.is_(None))
        .order_by(Task.created_at.desc())
        .limit(50)
        .all()
    )
    requests = (
        db.query(EmployeeRequest)
        .filter(EmployeeRequest.employee_id == emp.id)
        .order_by(EmployeeRequest.created_at.desc())
        .limit(50)
        .all()
    )
    goals = (
        db.query(EmployeeGoal)
        .filter(EmployeeGoal.employee_id == emp.id)
        .order_by(EmployeeGoal.created_at.desc())
        .all()
    )
    feedback = (
        db.query(PerformanceFeedback)
        .filter(PerformanceFeedback.employee_id == emp.id)
        .order_by(PerformanceFeedback.created_at.desc())
        .all()
    )
    audit_events = (
        db.query(AuditLog)
        .filter(AuditLog.actor_user_id == emp.user_id)
        .order_by(AuditLog.created_at.desc())
        .limit(30)
        .all()
    )

    return {
        "tasks": [
            {
                "id": t.id,
                "task_number": t.task_number,
                "title": t.title,
                "priority": t.priority,
                "status": t.status,
                "progress_percent": t.progress_percent,
                "due_date": t.due_date,
            }
            for t in tasks
        ],
        "requests": [
            {
                "id": r.id,
                "request_number": r.request_number,
                "title": r.title,
                "department_name": r.department.name if r.department else None,
                "status": r.status,
                "created_at": r.created_at,
            }
            for r in requests
        ],
        "goals": [
            {
                "id": g.id,
                "title": g.title,
                "category": g.category,
                "progress_percent": g.progress_percent,
                "status": g.status,
                "due_date": g.due_date,
                "training_module": g.training_module,
                "training_progress_percent": g.training_progress_percent,
            }
            for g in goals
        ],
        "feedback": [
            {
                "id": f.id,
                "author_name": f.author.full_name if f.author else None,
                "feedback_type": f.feedback_type,
                "comment": f.comment,
                "created_at": f.created_at,
            }
            for f in feedback
        ],
        "activity_history": [
            {
                "id": a.id,
                "action": a.action,
                "summary": a.summary,
                "created_at": a.created_at,
            }
            for a in audit_events
        ],
    }
