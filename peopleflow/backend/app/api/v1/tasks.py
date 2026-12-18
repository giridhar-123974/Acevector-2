"""Intelligent Task Management endpoints with RBAC, blocker reporting, and manager review."""

from datetime import date, datetime, timezone
from pathlib import Path
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_current_employee,
    get_current_user,
    get_user_permissions,
    require_any_permission,
    require_permissions,
)
from app.core.config import settings
from app.core.database import get_db, transactional_session
from app.core.exceptions import ForbiddenError, NotFoundError, PeopleFlowError
from app.models.auth import Department, Employee, Team, User
from app.models.tasks import Task, TaskApproval, TaskAttachment, TaskComment, TaskUpdate
from app.schemas.tasks import (
    ALLOWED_TASK_PRIORITIES,
    ALLOWED_TASK_STATUSES,
    SubtaskItem,
    TaskApprovalOut,
    TaskAttachmentOut,
    TaskCommentIn,
    TaskCommentOut,
    TaskCreate,
    TaskDecisionIn,
    TaskEdit,
    TaskOut,
    TaskProgressUpdateIn,
    TaskSubmitIn,
    TaskUpdateOut,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification

router = APIRouter(prefix="/tasks", tags=["Tasks"])

ALLOWED_TASK_EXTENSIONS = {".pdf", ".docx", ".doc", ".png", ".jpg", ".jpeg", ".txt", ".csv", ".xlsx", ".md"}


def _serialize_task(task: Task) -> TaskOut:
    return TaskOut(
        id=task.id,
        task_number=task.task_number,
        title=task.title,
        description=task.description,
        instructions=task.instructions,
        department_id=task.department_id,
        department_name=task.department.name if task.department else None,
        team_id=task.team_id,
        team_name=task.team.name if task.team else None,
        assigned_to_employee_id=task.assigned_to_employee_id,
        assigned_to_name=task.assigned_to.full_name if task.assigned_to else None,
        assigned_by_manager_id=task.assigned_by_manager_id,
        assigned_by_name=task.assigned_by.full_name if task.assigned_by else None,
        priority=task.priority,
        status=task.status,
        progress_percent=task.progress_percent,
        start_date=task.start_date,
        due_date=task.due_date,
        estimated_hours=task.estimated_hours,
        approval_required=task.approval_required,
        related_project=task.related_project,
        blocker_reason=task.blocker_reason,
        subtasks=[SubtaskItem(**s) for s in (task.subtasks_json or [])],
        submitted_at=task.submitted_at,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
        updates=[
            TaskUpdateOut(
                id=u.id,
                task_id=u.task_id,
                updated_by_user_id=u.updated_by_user_id,
                updated_by_name=u.updated_by.full_name if u.updated_by else None,
                previous_status=u.previous_status,
                new_status=u.new_status,
                progress_percent=u.progress_percent,
                notes=u.notes,
                blocker_reason=u.blocker_reason,
                created_at=u.created_at,
            )
            for u in (task.updates or [])
        ],
        comments=[
            TaskCommentOut(
                id=c.id,
                task_id=c.task_id,
                author_user_id=c.author_user_id,
                author_name=c.author.full_name if c.author else None,
                body=c.body,
                created_at=c.created_at,
            )
            for c in (task.comments or [])
        ],
        attachments=[TaskAttachmentOut.model_validate(a) for a in (task.attachments or [])],
        approvals=[
            TaskApprovalOut(
                id=a.id,
                task_id=a.task_id,
                requester_employee_id=a.requester_employee_id,
                requester_name=a.requester.full_name if a.requester else None,
                reviewer_employee_id=a.reviewer_employee_id,
                reviewer_name=a.reviewer.full_name if a.reviewer else None,
                decision=a.decision,
                comments=a.comments,
                decided_at=a.decided_at,
            )
            for a in (task.approvals or [])
        ],
    )


def _assert_task_view_access(task: Task, user: User, perms: set[str]) -> None:
    if "tasks:read_all" in perms:
        return
    emp = user.employee
    if not emp:
        raise ForbiddenError("No employee profile found.")
    if task.assigned_to_employee_id == emp.id or task.assigned_by_manager_id == emp.id:
        return
    if "tasks:read_department" in perms and task.department_id == emp.department_id:
        return
    if "tasks:read_team" in perms and emp.team_id and task.team_id == emp.team_id:
        return
    raise ForbiddenError("You are not authorized to view this task.")


def _assert_task_review_access(task: Task, user: User, perms: set[str]) -> None:
    emp = user.employee
    if not emp:
        raise ForbiddenError("No employee profile found.")
    if task.assigned_to_employee_id == emp.id and "roles:manage" not in perms:
        raise ForbiddenError("Employees cannot approve or reject their own task submissions.")
    if "tasks:read_all" in perms or "tasks:approve" in perms:
        if "tasks:read_all" in perms:
            return
        if task.assigned_by_manager_id == emp.id or task.department_id == emp.department_id:
            return
    if "tasks:review" in perms and (
        task.assigned_by_manager_id == emp.id
        or (emp.team_id and task.team_id == emp.team_id)
    ):
        return
    raise ForbiddenError("You are not authorized to review this task.")


@router.get("", response_model=List[TaskOut])
def list_tasks(
    mine_only: bool = Query(default=False),
    department_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    assigned_to_employee_id: Optional[int] = Query(default=None),
    overdue_only: bool = Query(default=False),
    search: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=300),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(current_user)
    emp = current_user.employee
    query = db.query(Task).filter(Task.deleted_at.is_(None))

    if mine_only or "tasks:read_all" not in perms:
        if not mine_only and "tasks:read_department" in perms and emp:
            query = query.filter(
                (Task.department_id == emp.department_id)
                | (Task.assigned_to_employee_id == emp.id)
                | (Task.assigned_by_manager_id == emp.id)
            )
        elif not mine_only and "tasks:read_team" in perms and emp:
            query = query.filter(
                (Task.team_id == (emp.team_id or -1))
                | (Task.assigned_to_employee_id == emp.id)
                | (Task.assigned_by_manager_id == emp.id)
            )
        else:
            if not emp:
                return []
            query = query.filter(Task.assigned_to_employee_id == emp.id)

    if department_id is not None:
        query = query.filter(Task.department_id == department_id)
    if status_filter:
        query = query.filter(Task.status == status_filter)
    if priority:
        query = query.filter(Task.priority == priority)
    if assigned_to_employee_id is not None:
        query = query.filter(Task.assigned_to_employee_id == assigned_to_employee_id)
    if overdue_only:
        today = date.today()
        query = query.filter(
            Task.due_date.is_not(None),
            Task.due_date < today,
            Task.status.notin_(["Completed", "Cancelled"]),
        )
    if search:
        pat = f"%{search.strip()}%"
        query = query.filter((Task.task_number.ilike(pat)) | (Task.title.ilike(pat)) | (Task.related_project.ilike(pat)))

    tasks = query.order_by(Task.created_at.desc()).offset(skip).limit(limit).all()
    return [_serialize_task(t) for t in tasks]


@router.post("", response_model=TaskOut, status_code=status.HTTP_201_CREATED)
def create_task(
    request: Request,
    payload: TaskCreate,
    current_user: User = Depends(require_permissions("tasks:create")),
    manager_emp: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    if payload.priority not in ALLOWED_TASK_PRIORITIES:
        raise PeopleFlowError(f"Invalid priority. Allowed: {', '.join(sorted(ALLOWED_TASK_PRIORITIES))}")

    dept = db.query(Department).filter(Department.id == payload.department_id).first()
    if not dept:
        raise NotFoundError("Department")

    assignee = db.query(Employee).filter(Employee.id == payload.assigned_to_employee_id).first()
    if not assignee:
        raise NotFoundError("Assigned Employee")

    perms = get_user_permissions(current_user)
    if "tasks:read_all" not in perms and "roles:manage" not in perms:
        if dept.id != manager_emp.department_id and assignee.manager_id != manager_emp.id:
            raise ForbiddenError("Managers can only assign tasks within their department or direct team.")

    if payload.team_id is not None:
        team = db.query(Team).filter(Team.id == payload.team_id).first()
        if not team:
            raise NotFoundError("Team")

    now = datetime.now(timezone.utc)
    task_number = f"TSK-{now.year}-{uuid.uuid4().hex[:6].upper()}"

    with transactional_session(db):
        task = Task(
            task_number=task_number,
            title=payload.title.strip(),
            description=payload.description.strip(),
            instructions=payload.instructions,
            department_id=dept.id,
            team_id=payload.team_id or assignee.team_id,
            assigned_to_employee_id=assignee.id,
            assigned_by_manager_id=manager_emp.id,
            priority=payload.priority,
            status="Not Started",
            progress_percent=0,
            start_date=payload.start_date or date.today(),
            due_date=payload.due_date,
            estimated_hours=payload.estimated_hours,
            approval_required=payload.approval_required,
            related_project=payload.related_project,
            subtasks_json=[s.model_dump() for s in payload.subtasks],
        )
        db.add(task)
        db.flush()

        db.add(
            TaskUpdate(
                task_id=task.id,
                updated_by_user_id=current_user.id,
                previous_status="Not Started",
                new_status="Not Started",
                progress_percent=0,
                notes=f"Task created and assigned to {assignee.full_name}.",
            )
        )

        create_notification(
            db,
            user_id=assignee.user_id,
            event_type="assignment",
            title=f"New task assigned: {task_number}",
            message=f"{manager_emp.full_name} assigned '{task.title}' ({task.priority} priority).",
            entity_type="task",
            entity_id=task.id,
        )

        record_audit_event(
            db,
            action="task.created",
            entity_type="task",
            entity_id=task.id,
            summary=f"Created task {task_number} for {assignee.full_name}",
            actor=current_user,
            details={"priority": task.priority, "due_date": str(task.due_date)},
            ip_address=get_client_ip(request),
        )

    db.refresh(task)
    return _serialize_task(task)


@router.get("/{task_id}", response_model=TaskOut)
def get_task(
    task_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.deleted_at.is_(None)).first()
    if not task:
        raise NotFoundError("Task")
    _assert_task_view_access(task, current_user, get_user_permissions(current_user))
    return _serialize_task(task)


@router.patch("/{task_id}", response_model=TaskOut)
def edit_task(
    request: Request,
    task_id: int,
    payload: TaskEdit,
    current_user: User = Depends(require_any_permission("tasks:create", "tasks:assign")),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.deleted_at.is_(None)).first()
    if not task:
        raise NotFoundError("Task")
    perms = get_user_permissions(current_user)
    _assert_task_view_access(task, current_user, perms)

    updates = payload.model_dump(exclude_unset=True)
    if "priority" in updates and updates["priority"] not in ALLOWED_TASK_PRIORITIES:
        raise PeopleFlowError("Invalid priority.")
    if "status" in updates and updates["status"] not in ALLOWED_TASK_STATUSES:
        raise PeopleFlowError("Invalid task status.")

    with transactional_session(db):
        old_assignee_id = task.assigned_to_employee_id
        for key, value in updates.items():
            if key == "subtasks":
                task.subtasks_json = value
            else:
                setattr(task, key, value)

        if "assigned_to_employee_id" in updates and updates["assigned_to_employee_id"] != old_assignee_id:
            new_emp = db.query(Employee).filter(Employee.id == task.assigned_to_employee_id).first()
            if not new_emp:
                raise NotFoundError("Assigned Employee")
            create_notification(
                db,
                user_id=new_emp.user_id,
                event_type="assignment",
                title=f"Task reassigned to you: {task.task_number}",
                message=f"You have been assigned '{task.title}'.",
                entity_type="task",
                entity_id=task.id,
            )

        record_audit_event(
            db,
            action="task.edited",
            entity_type="task",
            entity_id=task.id,
            summary=f"Edited task {task.task_number}",
            actor=current_user,
            details={"fields": sorted(updates.keys())},
            ip_address=get_client_ip(request),
        )

    db.refresh(task)
    return _serialize_task(task)


@router.post("/{task_id}/updates", response_model=TaskOut)
def update_task_progress(
    request: Request,
    task_id: int,
    payload: TaskProgressUpdateIn,
    current_user: User = Depends(require_permissions("tasks:update_own")),
    emp: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Employee or authorized manager updates progress %, status, or reports a blocker."""
    task = db.query(Task).filter(Task.id == task_id, Task.deleted_at.is_(None)).first()
    if not task:
        raise NotFoundError("Task")
    perms = get_user_permissions(current_user)
    _assert_task_view_access(task, current_user, perms)

    is_assignee = task.assigned_to_employee_id == emp.id
    if not is_assignee and "tasks:assign" not in perms:
        raise ForbiddenError("Only the assigned employee or authorized manager can post progress updates.")

    prev_status = task.status
    new_status = payload.status or prev_status
    if new_status not in ALLOWED_TASK_STATUSES:
        raise PeopleFlowError("Invalid task status.")

    if new_status == "Completed" and task.approval_required:
        raise PeopleFlowError("This task requires manager review. Use Submit for Review instead of marking Completed directly.")

    if new_status == "Blocked" and not (payload.blocker_reason and payload.blocker_reason.strip()):
        raise PeopleFlowError("Please provide a blocker reason when marking a task as Blocked.")

    with transactional_session(db):
        task.status = new_status
        task.progress_percent = payload.progress_percent
        if payload.blocker_reason is not None:
            task.blocker_reason = payload.blocker_reason.strip() or None
        elif new_status != "Blocked":
            task.blocker_reason = None

        if payload.subtasks is not None:
            task.subtasks_json = [s.model_dump() for s in payload.subtasks]

        if new_status == "Completed":
            task.completed_at = datetime.now(timezone.utc)

        db.add(
            TaskUpdate(
                task_id=task.id,
                updated_by_user_id=current_user.id,
                previous_status=prev_status,
                new_status=new_status,
                progress_percent=payload.progress_percent,
                notes=payload.notes,
                blocker_reason=payload.blocker_reason,
            )
        )

        if task.assigned_by and task.assigned_by.user_id != current_user.id:
            event_type = "overdue" if new_status == "Blocked" else "status_update"
            title = (
                f"Blocker reported on {task.task_number}"
                if new_status == "Blocked"
                else f"Task update on {task.task_number} ({payload.progress_percent}%)"
            )
            msg = payload.blocker_reason if new_status == "Blocked" else (payload.notes or f"Status: {new_status}")
            create_notification(
                db,
                user_id=task.assigned_by.user_id,
                event_type=event_type,
                title=title,
                message=f"{emp.full_name}: {msg}",
                entity_type="task",
                entity_id=task.id,
            )

        record_audit_event(
            db,
            action="task.progress_updated",
            entity_type="task",
            entity_id=task.id,
            summary=f"{task.task_number} updated: {prev_status} -> {new_status} ({payload.progress_percent}%)",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(task)
    return _serialize_task(task)


@router.post("/{task_id}/submit", response_model=TaskOut)
def submit_task_for_review(
    request: Request,
    task_id: int,
    payload: TaskSubmitIn,
    current_user: User = Depends(require_permissions("tasks:update_own")),
    emp: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.deleted_at.is_(None)).first()
    if not task:
        raise NotFoundError("Task")
    if task.assigned_to_employee_id != emp.id:
        raise ForbiddenError("Only the assigned employee can submit this task for review.")

    now = datetime.now(timezone.utc)
    prev_status = task.status
    target_status = "Submitted for Review" if task.approval_required else "Completed"

    with transactional_session(db):
        task.status = target_status
        task.progress_percent = 100
        task.blocker_reason = None
        task.submitted_at = now
        if not task.approval_required:
            task.completed_at = now

        db.add(
            TaskUpdate(
                task_id=task.id,
                updated_by_user_id=current_user.id,
                previous_status=prev_status,
                new_status=target_status,
                progress_percent=100,
                notes=payload.notes or "Submitted completed work for review.",
            )
        )

        if task.assigned_by:
            create_notification(
                db,
                user_id=task.assigned_by.user_id,
                event_type="approval_required",
                title=f"Work submitted for review: {task.task_number}",
                message=f"{emp.full_name} submitted '{task.title}' for your review.",
                entity_type="task",
                entity_id=task.id,
            )

        record_audit_event(
            db,
            action="task.submitted",
            entity_type="task",
            entity_id=task.id,
            summary=f"Submitted {task.task_number} ({target_status})",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(task)
    return _serialize_task(task)


@router.post("/{task_id}/approve", response_model=TaskOut)
def approve_task_submission(
    request: Request,
    task_id: int,
    payload: TaskDecisionIn,
    current_user: User = Depends(require_any_permission("tasks:approve", "tasks:review")),
    reviewer: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.deleted_at.is_(None)).first()
    if not task:
        raise NotFoundError("Task")
    _assert_task_review_access(task, current_user, get_user_permissions(current_user))

    now = datetime.now(timezone.utc)
    prev_status = task.status

    with transactional_session(db):
        task.status = "Completed"
        task.progress_percent = 100
        task.completed_at = now
        db.add(
            TaskApproval(
                task_id=task.id,
                requester_employee_id=task.assigned_to_employee_id,
                reviewer_employee_id=reviewer.id,
                decision="Approved",
                comments=payload.comments or "Approved",
                decided_at=now,
            )
        )
        db.add(
            TaskUpdate(
                task_id=task.id,
                updated_by_user_id=current_user.id,
                previous_status=prev_status,
                new_status="Completed",
                progress_percent=100,
                notes=f"Approved by {reviewer.full_name}. {payload.comments or ''}".strip(),
            )
        )
        if task.assigned_to:
            create_notification(
                db,
                user_id=task.assigned_to.user_id,
                event_type="approved",
                title=f"Task approved: {task.task_number}",
                message=f"{reviewer.full_name} approved '{task.title}'.",
                entity_type="task",
                entity_id=task.id,
            )
        record_audit_event(
            db,
            action="task.approved",
            entity_type="task",
            entity_id=task.id,
            summary=f"Approved task {task.task_number}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(task)
    return _serialize_task(task)


@router.post("/{task_id}/reject", response_model=TaskOut)
def reject_task_submission(
    request: Request,
    task_id: int,
    payload: TaskDecisionIn,
    current_user: User = Depends(require_any_permission("tasks:approve", "tasks:review")),
    reviewer: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.deleted_at.is_(None)).first()
    if not task:
        raise NotFoundError("Task")
    _assert_task_review_access(task, current_user, get_user_permissions(current_user))

    if not payload.comments or not payload.comments.strip():
        raise PeopleFlowError("Please provide feedback comments when rejecting or requesting changes.")

    now = datetime.now(timezone.utc)
    prev_status = task.status
    new_status = "Changes Requested"
    decision = "Changes Requested" if payload.request_changes else "Rejected"

    with transactional_session(db):
        task.status = new_status
        task.completed_at = None
        db.add(
            TaskApproval(
                task_id=task.id,
                requester_employee_id=task.assigned_to_employee_id,
                reviewer_employee_id=reviewer.id,
                decision=decision,
                comments=payload.comments.strip(),
                decided_at=now,
            )
        )
        db.add(
            TaskUpdate(
                task_id=task.id,
                updated_by_user_id=current_user.id,
                previous_status=prev_status,
                new_status=new_status,
                progress_percent=task.progress_percent,
                notes=f"{decision} by {reviewer.full_name}: {payload.comments.strip()}",
            )
        )
        if task.assigned_to:
            create_notification(
                db,
                user_id=task.assigned_to.user_id,
                event_type="rejected",
                title=f"Changes requested on {task.task_number}",
                message=f"{reviewer.full_name}: {payload.comments.strip()}",
                entity_type="task",
                entity_id=task.id,
            )
        record_audit_event(
            db,
            action="task.rejected",
            entity_type="task",
            entity_id=task.id,
            summary=f"{decision} on {task.task_number}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(task)
    return _serialize_task(task)


@router.post("/{task_id}/comments", response_model=TaskCommentOut, status_code=status.HTTP_201_CREATED)
def add_task_comment(
    task_id: int,
    payload: TaskCommentIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.deleted_at.is_(None)).first()
    if not task:
        raise NotFoundError("Task")
    _assert_task_view_access(task, current_user, get_user_permissions(current_user))

    with transactional_session(db):
        comment = TaskComment(
            task_id=task.id,
            author_user_id=current_user.id,
            body=payload.body.strip(),
        )
        db.add(comment)
        db.flush()

        target_emp = task.assigned_by if (current_user.employee and task.assigned_to_employee_id == current_user.employee.id) else task.assigned_to
        if target_emp and target_emp.user_id != current_user.id:
            create_notification(
                db,
                user_id=target_emp.user_id,
                event_type="status_update",
                title=f"New comment on {task.task_number}",
                message=f"{current_user.full_name}: {payload.body[:120]}",
                entity_type="task",
                entity_id=task.id,
            )

    db.refresh(comment)
    return TaskCommentOut(
        id=comment.id,
        task_id=comment.task_id,
        author_user_id=comment.author_user_id,
        author_name=current_user.full_name,
        body=comment.body,
        created_at=comment.created_at,
    )


@router.post("/{task_id}/attachments", response_model=TaskAttachmentOut, status_code=status.HTTP_201_CREATED)
async def upload_task_attachment(
    task_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.deleted_at.is_(None)).first()
    if not task:
        raise NotFoundError("Task")
    _assert_task_view_access(task, current_user, get_user_permissions(current_user))

    filename = Path(file.filename or "evidence.txt").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_TASK_EXTENSIONS:
        raise PeopleFlowError(f"Unsupported file extension '{ext}'.")

    data = await file.read()
    if len(data) > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise PeopleFlowError(f"File exceeds {settings.MAX_UPLOAD_SIZE_MB} MB limit.")

    upload_dir = Path(settings.UPLOAD_DIR) / "tasks" / str(task.id)
    upload_dir.mkdir(parents=True, exist_ok=True)
    dest = upload_dir / f"{uuid.uuid4().hex[:8]}_{filename}"
    dest.write_bytes(data)

    with transactional_session(db):
        att = TaskAttachment(
            task_id=task.id,
            uploaded_by_user_id=current_user.id,
            file_name=filename,
            content_type=file.content_type or "application/octet-stream",
            file_size_bytes=len(data),
            storage_path=str(dest),
        )
        db.add(att)
        db.flush()

    db.refresh(att)
    return TaskAttachmentOut.model_validate(att)


@router.get("/{task_id}/attachments/{attachment_id}")
def download_task_attachment(
    task_id: int,
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter(Task.id == task_id, Task.deleted_at.is_(None)).first()
    if not task:
        raise NotFoundError("Task")
    _assert_task_view_access(task, current_user, get_user_permissions(current_user))

    att = db.query(TaskAttachment).filter(
        TaskAttachment.id == attachment_id,
        TaskAttachment.task_id == task.id,
    ).first()
    if not att or not Path(att.storage_path).exists():
        raise NotFoundError("Attachment")
    return FileResponse(path=att.storage_path, filename=att.file_name, media_type=att.content_type)
