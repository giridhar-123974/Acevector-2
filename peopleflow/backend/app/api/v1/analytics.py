"""Real database-backed analytics, department/task metrics, role dashboards, and CSV export."""

from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
import io
from typing import Optional

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_user_permissions, require_any_permission
from app.core.database import get_db
from app.models.auth import Department, Employee, User
from app.models.onboarding import OnboardingRecord, OnboardingTask
from app.models.requests import EmployeeRequest, Ticket
from app.models.tasks import Task, TaskUpdate
from app.models.workflows import Approval
from app.services.pdf_report import build_analytics_pdf

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def _filter_by_date(dt: Optional[datetime], date_from: Optional[date], date_to: Optional[date]) -> bool:
    if dt is None:
        return True
    d = dt.date()
    if date_from and d < date_from:
        return False
    if date_to and d > date_to:
        return False
    return True


@router.get("/summary")
def get_analytics_summary(
    department_id: Optional[int] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    current_user: User = Depends(
        require_any_permission(
            "analytics:read_department",
            "analytics:read_all",
            "hr_dashboard:read",
            "manager_dashboard:read",
            "executive_dashboard:read",
        )
    ),
    db: Session = Depends(get_db),
):
    """Compute live workforce, task, request, approval, and onboarding metrics from persisted records."""
    now = datetime.now(timezone.utc)
    today = date.today()
    perms = get_user_permissions(current_user)
    viewer_emp = current_user.employee

    # Scope department filter automatically for department-only managers
    effective_dept_id = department_id
    if (
        effective_dept_id is None
        and "analytics:read_all" not in perms
        and "hr_dashboard:read" not in perms
        and "executive_dashboard:read" not in perms
        and viewer_emp is not None
    ):
        effective_dept_id = viewer_emp.department_id

    emp_q = db.query(Employee).filter(Employee.deleted_at.is_(None))
    if effective_dept_id is not None:
        emp_q = emp_q.filter(Employee.department_id == effective_dept_id)
    employees = emp_q.all()

    active_employees = sum(1 for e in employees if e.employment_status == "active")
    thirty_days_ago = today - timedelta(days=30)
    new_joiners = sum(1 for e in employees if e.joining_date >= thirty_days_ago)
    dept_emp_counts = Counter(e.department.name if e.department else "Unassigned" for e in employees)

    # Tasks
    task_q = db.query(Task).filter(Task.deleted_at.is_(None))
    if effective_dept_id is not None:
        task_q = task_q.filter(Task.department_id == effective_dept_id)
    all_tasks = [t for t in task_q.all() if _filter_by_date(t.created_at, date_from, date_to)]

    completed_tasks = sum(1 for t in all_tasks if t.status == "Completed")
    in_progress_tasks = sum(1 for t in all_tasks if t.status == "In Progress")
    blocked_tasks = sum(1 for t in all_tasks if t.status == "Blocked")
    awaiting_review_tasks = sum(1 for t in all_tasks if t.status == "Submitted for Review")
    pending_tasks = sum(1 for t in all_tasks if t.status in {"Not Started", "In Progress", "Blocked", "Changes Requested", "Submitted for Review"})
    overdue_tasks = sum(
        1 for t in all_tasks
        if t.due_date and t.due_date < today and t.status not in {"Completed", "Cancelled"}
    )

    task_completion_hours = []
    for t in all_tasks:
        if t.completed_at and t.created_at:
            c_dt = t.completed_at if t.completed_at.tzinfo else t.completed_at.replace(tzinfo=timezone.utc)
            s_dt = t.created_at if t.created_at.tzinfo else t.created_at.replace(tzinfo=timezone.utc)
            task_completion_hours.append(max(0.0, (c_dt - s_dt).total_seconds() / 3600.0))
    avg_task_completion_hours = round(sum(task_completion_hours) / len(task_completion_hours), 2) if task_completion_hours else 0.0

    total_tasks = len(all_tasks)
    task_completion_rate_pct = round((completed_tasks / total_tasks) * 100.0, 1) if total_tasks else 0.0
    overdue_task_pct = round((overdue_tasks / total_tasks) * 100.0, 1) if total_tasks else 0.0
    blocked_task_pct = round((blocked_tasks / total_tasks) * 100.0, 1) if total_tasks else 0.0

    task_dept_counts = Counter(t.department.name if t.department else "Unassigned" for t in all_tasks)
    task_status_counts = Counter(t.status for t in all_tasks)

    emp_workload_map = defaultdict(lambda: {"assigned": 0, "completed": 0, "blocked": 0, "in_review": 0})
    for t in all_tasks:
        ename = t.assigned_to.full_name if t.assigned_to else "Unassigned"
        emp_workload_map[ename]["assigned"] += 1
        if t.status == "Completed":
            emp_workload_map[ename]["completed"] += 1
        elif t.status == "Blocked":
            emp_workload_map[ename]["blocked"] += 1
        elif t.status == "Submitted for Review":
            emp_workload_map[ename]["in_review"] += 1

    upcoming_deadlines = [
        {
            "task_number": t.task_number,
            "title": t.title,
            "assignee": t.assigned_to.full_name if t.assigned_to else "Unassigned",
            "due_date": str(t.due_date),
            "status": t.status,
            "priority": t.priority,
        }
        for t in sorted(
            [x for x in all_tasks if x.due_date and x.status not in {"Completed", "Cancelled"}],
            key=lambda x: x.due_date,
        )[:6]
    ]

    # Requests & Tickets
    tck_q = db.query(Ticket)
    req_q = db.query(EmployeeRequest)
    if effective_dept_id is not None:
        tck_q = tck_q.filter(Ticket.department_id == effective_dept_id)
        req_q = req_q.filter(EmployeeRequest.department_id == effective_dept_id)

    tickets = [t for t in tck_q.all() if _filter_by_date(t.created_at, date_from, date_to)]
    requests = [r for r in req_q.all() if _filter_by_date(r.created_at, date_from, date_to)]
    approvals = db.query(Approval).all()

    total_requests = len(requests)
    resolved_statuses = {"Resolved", "Closed"}
    open_requests = sum(1 for t in tickets if t.status not in resolved_statuses and t.status != "Rejected")
    resolved_requests = sum(1 for t in tickets if t.status in resolved_statuses)
    pending_approvals = sum(1 for a in approvals if a.status == "Pending")

    overdue_requests = 0
    for t in tickets:
        if t.due_at and t.status not in resolved_statuses and t.status != "Rejected":
            due = t.due_at if t.due_at.tzinfo else t.due_at.replace(tzinfo=timezone.utc)
            if now > due:
                overdue_requests += 1

    dept_counts = Counter(t.department.name if t.department else "Unassigned" for t in tickets)
    category_counts = Counter(t.category for t in tickets)
    status_counts = Counter(t.status for t in tickets)

    resolution_hours = []
    for t in tickets:
        if t.resolved_at and t.created_at:
            resolved_dt = t.resolved_at if t.resolved_at.tzinfo else t.resolved_at.replace(tzinfo=timezone.utc)
            created_dt = t.created_at if t.created_at.tzinfo else t.created_at.replace(tzinfo=timezone.utc)
            resolution_hours.append(max(0.0, (resolved_dt - created_dt).total_seconds() / 3600.0))
    avg_resolution_hours = round(sum(resolution_hours) / len(resolution_hours), 2) if resolution_hours else 0.0

    approval_wait_hours = []
    for a in approvals:
        if a.decided_at and a.created_at:
            d_dt = a.decided_at if a.decided_at.tzinfo else a.decided_at.replace(tzinfo=timezone.utc)
            c_dt = a.created_at if a.created_at.tzinfo else a.created_at.replace(tzinfo=timezone.utc)
            approval_wait_hours.append(max(0.0, (d_dt - c_dt).total_seconds() / 3600.0))
    avg_approval_wait_hours = round(sum(approval_wait_hours) / len(approval_wait_hours), 2) if approval_wait_hours else 0.0

    corrected_count = sum(1 for r in requests if r.was_manually_corrected)
    ai_accuracy_pct = round(((total_requests - corrected_count) / total_requests) * 100.0, 1) if total_requests else 0.0
    eligible_auto = sum(1 for r in requests if r.is_auto_eligible)
    automated_pct = round(((eligible_auto - corrected_count) / eligible_auto) * 100.0, 1) if eligible_auto else 0.0
    human_intervention_pct = round((corrected_count / total_requests) * 100.0, 1) if total_requests else 0.0

    onboarding_records = db.query(OnboardingRecord).all()
    onboarding_tasks = db.query(OnboardingTask).all()
    total_ob_tasks = len(onboarding_tasks)
    completed_ob_tasks = sum(1 for t in onboarding_tasks if t.status == "Completed")
    onboarding_completion_pct = round((completed_ob_tasks / total_ob_tasks) * 100.0, 1) if total_ob_tasks else 0.0

    recent_updates = (
        db.query(TaskUpdate)
        .order_by(TaskUpdate.created_at.desc())
        .limit(8)
        .all()
    )

    return {
        "total_employees": len(employees),
        "active_employees": active_employees,
        "new_joiners": new_joiners,
        "department_employees": [{"department": k, "count": v} for k, v in sorted(dept_emp_counts.items())],
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "pending_tasks": pending_tasks,
        "in_progress_tasks": in_progress_tasks,
        "blocked_tasks": blocked_tasks,
        "overdue_tasks": overdue_tasks,
        "awaiting_review_tasks": awaiting_review_tasks,
        "avg_task_completion_hours": avg_task_completion_hours,
        "task_completion_rate_pct": task_completion_rate_pct,
        "overdue_task_pct": overdue_task_pct,
        "blocked_task_pct": blocked_task_pct,
        "task_department_distribution": [{"department": k, "count": v} for k, v in sorted(task_dept_counts.items())],
        "task_status_distribution": [{"status": k, "count": v} for k, v in sorted(task_status_counts.items())],
        "employee_workload": [{"employee": k, **v} for k, v in sorted(emp_workload_map.items())],
        "upcoming_deadlines": upcoming_deadlines,
        "recent_task_updates": [
            {
                "id": u.id,
                "task_number": u.task.task_number if u.task else None,
                "task_title": u.task.title if u.task else None,
                "user": u.updated_by.full_name if u.updated_by else "User",
                "new_status": u.new_status,
                "progress_percent": u.progress_percent,
                "notes": u.notes,
                "created_at": u.created_at,
            }
            for u in recent_updates
        ],
        "total_requests": total_requests,
        "open_requests": open_requests,
        "resolved_requests": resolved_requests,
        "pending_approvals": pending_approvals,
        "overdue_requests": overdue_requests,
        "avg_resolution_time_hours": avg_resolution_hours,
        "avg_approval_wait_hours": avg_approval_wait_hours,
        "ai_classification_accuracy_pct": ai_accuracy_pct,
        "eligible_requests_automated_pct": automated_pct,
        "human_intervention_rate_pct": human_intervention_pct,
        "onboarding_records_count": len(onboarding_records),
        "onboarding_completion_rate_pct": onboarding_completion_pct,
        "department_workload": [{"department": k, "count": v} for k, v in sorted(dept_counts.items())],
        "category_distribution": [{"category": k, "count": v} for k, v in category_counts.most_common()],
        "status_distribution": [{"status": k, "count": v} for k, v in sorted(status_counts.items())],
    }


@router.get("/departments")
def get_department_breakdown(
    _current_user: User = Depends(require_any_permission("analytics:read_department", "analytics:read_all", "hr_dashboard:read")),
    db: Session = Depends(get_db),
):
    depts = db.query(Department).order_by(Department.name.asc()).all()
    rows = []
    for d in depts:
        emp_count = db.query(Employee).filter(Employee.department_id == d.id, Employee.deleted_at.is_(None)).count()
        t_total = db.query(Task).filter(Task.department_id == d.id, Task.deleted_at.is_(None)).count()
        t_done = db.query(Task).filter(Task.department_id == d.id, Task.status == "Completed", Task.deleted_at.is_(None)).count()
        t_blocked = db.query(Task).filter(Task.department_id == d.id, Task.status == "Blocked", Task.deleted_at.is_(None)).count()
        req_open = db.query(Ticket).filter(Ticket.department_id == d.id, Ticket.status.notin_(["Resolved", "Closed", "Rejected"])).count()
        rows.append({
            "department_id": d.id,
            "code": d.code,
            "name": d.name,
            "employee_count": emp_count,
            "tasks_total": t_total,
            "tasks_completed": t_done,
            "tasks_blocked": t_blocked,
            "open_requests": req_open,
        })
    return rows


@router.get("/tasks")
def get_task_analytics(
    _current_user: User = Depends(require_any_permission("analytics:read_department", "analytics:read_all", "manager_dashboard:read")),
    db: Session = Depends(get_db),
):
    tasks = db.query(Task).filter(Task.deleted_at.is_(None)).all()
    by_status = Counter(t.status for t in tasks)
    by_priority = Counter(t.priority for t in tasks)
    return {
        "total": len(tasks),
        "by_status": [{"status": k, "count": v} for k, v in sorted(by_status.items())],
        "by_priority": [{"priority": k, "count": v} for k, v in sorted(by_priority.items())],
    }


@router.get("/export.csv")
def export_operations_csv(
    report_type: str = Query(default="tasks", pattern="^(tasks|requests)$"),
    _current_user: User = Depends(require_any_permission("analytics:read_department", "analytics:read_all", "hr_dashboard:read")),
    db: Session = Depends(get_db),
):
    """Export real database-backed task or request operations report as CSV."""
    output = io.StringIO()
    writer = csv.writer(output)

    if report_type == "tasks":
        writer.writerow(["Task Number", "Title", "Department", "Assignee", "Assigner", "Priority", "Status", "Progress %", "Due Date", "Blocker"])
        for t in db.query(Task).filter(Task.deleted_at.is_(None)).order_by(Task.created_at.desc()).all():
            writer.writerow([
                t.task_number,
                t.title,
                t.department.name if t.department else "",
                t.assigned_to.full_name if t.assigned_to else "",
                t.assigned_by.full_name if t.assigned_by else "",
                t.priority,
                t.status,
                t.progress_percent,
                str(t.due_date or ""),
                t.blocker_reason or "",
            ])
    else:
        writer.writerow(["Ticket Number", "Title", "Department", "Category", "Priority", "Status", "Requester", "Created At"])
        for tck in db.query(Ticket).order_by(Ticket.created_at.desc()).all():
            writer.writerow([
                tck.ticket_number,
                tck.title,
                tck.department.name if tck.department else "",
                tck.category,
                tck.priority,
                tck.status,
                tck.employee.full_name if tck.employee else "",
                tck.created_at.isoformat(),
            ])

    output.seek(0)
    filename = f"peopleflow_{report_type}_report.csv"
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export.pdf")
def export_operations_pdf(
    department_id: Optional[int] = Query(default=None),
    date_from: Optional[date] = Query(default=None),
    date_to: Optional[date] = Query(default=None),
    current_user: User = Depends(require_any_permission("analytics:read_department", "analytics:read_all", "hr_dashboard:read")),
    db: Session = Depends(get_db),
):
    """Export an executive PDF summary report from live database metrics."""
    summary = get_analytics_summary(
        department_id=department_id,
        date_from=date_from,
        date_to=date_to,
        current_user=current_user,
        db=db,
    )
    pdf_bytes = build_analytics_pdf(summary)
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="peopleflow_operations_report.pdf"'},
    )
