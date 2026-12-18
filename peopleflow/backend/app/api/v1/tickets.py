"""Ticket management endpoints: filtering, status updates, assignment, comments, and attachments."""

from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_current_user,
    get_user_permissions,
    require_permissions,
)
from app.api.v1.requests import serialize_ticket
from app.core.config import settings
from app.core.database import get_db, transactional_session
from app.core.exceptions import ForbiddenError, NotFoundError, PeopleFlowError
from app.core.permissions import ROLE_DEPARTMENT_SCOPE
from app.models.auth import Department, Employee, User
from app.models.requests import Ticket, TicketAttachment, TicketComment
from app.schemas.requests import (
    ALLOWED_TICKET_STATUSES,
    TicketAttachmentOut,
    TicketCommentCreate,
    TicketCommentOut,
    TicketOut,
    TicketUpdate,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification

router = APIRouter(prefix="/tickets", tags=["Tickets"])

ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".docx", ".doc", ".png", ".jpg", ".jpeg", ".txt", ".csv", ".xlsx"}


def _assert_ticket_access(db: Session, ticket: Ticket, user: User, perms: set[str], require_write: bool = False) -> None:
    emp = user.employee
    is_owner = emp is not None and ticket.employee_id == emp.id
    if "tickets:read_all" in perms or (require_write and "roles:manage" in perms):
        return

    if not require_write and is_owner:
        return

    role_code = user.role.code if user.role else ""
    allowed_depts = ROLE_DEPARTMENT_SCOPE.get(role_code, [])
    in_dept_scope = ticket.department is not None and (
        ticket.department.name in allowed_depts
        or (emp is not None and ticket.department_id == emp.department_id and "tickets:read_department" in perms)
    )
    if require_write:
        if "tickets:update" in perms and (in_dept_scope or "tickets:read_all" in perms):
            return
        raise ForbiddenError("You are not authorized to modify this ticket.")

    if in_dept_scope:
        return
    raise ForbiddenError("You are not authorized to access this ticket.")


@router.get("", response_model=List[TicketOut])
def list_tickets(
    department_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    assigned_to_employee_id: Optional[int] = Query(default=None),
    employee_id: Optional[int] = Query(default=None),
    date_from: Optional[datetime] = Query(default=None),
    date_to: Optional[datetime] = Query(default=None),
    search: Optional[str] = Query(default=None),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List tickets filtered by department, status, priority, date range, and assignee."""
    perms = get_user_permissions(current_user)
    emp = current_user.employee
    query = db.query(Ticket)

    if "tickets:read_all" not in perms:
        if "tickets:read_department" in perms:
            role_code = current_user.role.code if current_user.role else ""
            allowed_depts = ROLE_DEPARTMENT_SCOPE.get(role_code, [])
            dept_ids = [d.id for d in db.query(Department).filter(Department.name.in_(allowed_depts)).all()]
            if emp and not allowed_depts:
                dept_ids.append(emp.department_id)
            query = query.filter(
                (Ticket.department_id.in_(dept_ids)) | (Ticket.employee_id == (emp.id if emp else -1))
            )
        else:
            if not emp:
                return []
            query = query.filter(Ticket.employee_id == emp.id)

    if department_id is not None:
        query = query.filter(Ticket.department_id == department_id)
    if status_filter:
        query = query.filter(Ticket.status == status_filter)
    if priority:
        query = query.filter(Ticket.priority == priority)
    if assigned_to_employee_id is not None:
        query = query.filter(Ticket.assigned_to_employee_id == assigned_to_employee_id)
    if employee_id is not None:
        query = query.filter(Ticket.employee_id == employee_id)
    if date_from is not None:
        query = query.filter(Ticket.created_at >= date_from)
    if date_to is not None:
        query = query.filter(Ticket.created_at <= date_to)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter((Ticket.ticket_number.ilike(pattern)) | (Ticket.title.ilike(pattern)))

    tickets = query.order_by(Ticket.created_at.desc()).offset(skip).limit(limit).all()
    include_internal = "tickets:update" in perms
    return [serialize_ticket(t, include_internal_comments=include_internal) for t in tickets]


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise NotFoundError("Ticket")
    perms = get_user_permissions(current_user)
    _assert_ticket_access(db, ticket, current_user, perms, require_write=False)
    return serialize_ticket(ticket, include_internal_comments="tickets:update" in perms)


@router.patch("/{ticket_id}", response_model=TicketOut)
def update_ticket(
    request: Request,
    ticket_id: int,
    payload: TicketUpdate,
    current_user: User = Depends(require_permissions("tickets:update")),
    db: Session = Depends(get_db),
):
    """Update ticket status, priority, staff assignee, or resolution notes."""
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise NotFoundError("Ticket")
    perms = get_user_permissions(current_user)
    _assert_ticket_access(db, ticket, current_user, perms, require_write=True)

    updates = payload.model_dump(exclude_unset=True)
    if "status" in updates and updates["status"] not in ALLOWED_TICKET_STATUSES:
        raise PeopleFlowError(f"Invalid status. Allowed: {', '.join(ALLOWED_TICKET_STATUSES)}")

    now = datetime.now(timezone.utc)
    with transactional_session(db):
        old_status = ticket.status
        if "status" in updates:
            new_status = updates["status"]
            ticket.status = new_status
            if ticket.employee_request:
                ticket.employee_request.status = new_status
            if new_status == "Resolved" and not ticket.resolved_at:
                ticket.resolved_at = now
            if new_status == "Closed":
                if not ticket.resolved_at:
                    ticket.resolved_at = now
                ticket.closed_at = now

        if "priority" in updates:
            ticket.priority = updates["priority"]
            if ticket.employee_request:
                ticket.employee_request.priority = updates["priority"]

        if "assigned_to_employee_id" in updates:
            assignee_id = updates["assigned_to_employee_id"]
            if assignee_id is not None:
                assignee = db.query(Employee).filter(Employee.id == assignee_id).first()
                if not assignee:
                    raise NotFoundError("Assignee Employee")
                create_notification(
                    db,
                    user_id=assignee.user_id,
                    event_type="assignment",
                    title=f"Ticket assigned: {ticket.ticket_number}",
                    message=f"You have been assigned ticket '{ticket.title}' ({ticket.priority}).",
                    entity_type="ticket",
                    entity_id=ticket.id,
                )
            ticket.assigned_to_employee_id = assignee_id

        if "resolution_notes" in updates:
            ticket.resolution_notes = updates["resolution_notes"]

        if ticket.employee and "status" in updates and updates["status"] != old_status:
            create_notification(
                db,
                user_id=ticket.employee.user_id,
                event_type="status_update",
                title=f"Ticket updated: {ticket.ticket_number}",
                message=f"Status changed from {old_status} to {ticket.status}.",
                entity_type="ticket",
                entity_id=ticket.id,
            )

        record_audit_event(
            db,
            action="ticket.updated",
            entity_type="ticket",
            entity_id=ticket.id,
            summary=f"Updated {ticket.ticket_number}: {old_status} -> {ticket.status}",
            actor=current_user,
            details=updates,
            ip_address=get_client_ip(request),
        )

    db.refresh(ticket)
    return serialize_ticket(ticket, include_internal_comments=True)


@router.post("/{ticket_id}/comments", response_model=TicketCommentOut, status_code=status.HTTP_201_CREATED)
def add_ticket_comment(
    request: Request,
    ticket_id: int,
    payload: TicketCommentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise NotFoundError("Ticket")

    perms = get_user_permissions(current_user)
    _assert_ticket_access(db, ticket, current_user, perms, require_write=False)
    is_internal = payload.is_internal and ("tickets:update" in perms)

    with transactional_session(db):
        comment = TicketComment(
            ticket_id=ticket.id,
            author_user_id=current_user.id,
            body=payload.body.strip(),
            is_internal=is_internal,
        )
        db.add(comment)
        db.flush()

        if not is_internal and ticket.employee and ticket.employee.user_id != current_user.id:
            create_notification(
                db,
                user_id=ticket.employee.user_id,
                event_type="status_update",
                title=f"New comment on {ticket.ticket_number}",
                message=f"{current_user.full_name}: {payload.body[:120]}",
                entity_type="ticket",
                entity_id=ticket.id,
            )

        record_audit_event(
            db,
            action="ticket.comment_added",
            entity_type="ticket",
            entity_id=ticket.id,
            summary=f"Added comment on {ticket.ticket_number}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(comment)
    return TicketCommentOut(
        id=comment.id,
        ticket_id=comment.ticket_id,
        author_user_id=comment.author_user_id,
        author_name=current_user.full_name,
        body=comment.body,
        is_internal=comment.is_internal,
        created_at=comment.created_at,
    )


@router.post("/{ticket_id}/attachments", response_model=TicketAttachmentOut, status_code=status.HTTP_201_CREATED)
async def upload_ticket_attachment(
    request: Request,
    ticket_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise NotFoundError("Ticket")
    perms = get_user_permissions(current_user)
    _assert_ticket_access(db, ticket, current_user, perms, require_write=False)

    filename = Path(file.filename or "attachment.txt").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTENSIONS:
        raise PeopleFlowError(f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_UPLOAD_EXTENSIONS))}")

    data = await file.read()
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if len(data) > max_bytes:
        raise PeopleFlowError(f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB.")

    upload_root = Path(settings.UPLOAD_DIR) / "tickets" / str(ticket.id)
    upload_root.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex[:8]}_{filename}"
    dest = upload_root / safe_name
    dest.write_bytes(data)

    with transactional_session(db):
        attachment = TicketAttachment(
            ticket_id=ticket.id,
            uploaded_by_user_id=current_user.id,
            file_name=filename,
            content_type=file.content_type or "application/octet-stream",
            file_size_bytes=len(data),
            storage_path=str(dest),
        )
        db.add(attachment)
        db.flush()
        record_audit_event(
            db,
            action="ticket.attachment_uploaded",
            entity_type="ticket",
            entity_id=ticket.id,
            summary=f"Uploaded attachment '{filename}' on {ticket.ticket_number}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(attachment)
    return TicketAttachmentOut.model_validate(attachment)


@router.get("/{ticket_id}/attachments/{attachment_id}")
def download_ticket_attachment(
    ticket_id: int,
    attachment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ticket = db.query(Ticket).filter(Ticket.id == ticket_id).first()
    if not ticket:
        raise NotFoundError("Ticket")
    perms = get_user_permissions(current_user)
    _assert_ticket_access(db, ticket, current_user, perms, require_write=False)

    att = db.query(TicketAttachment).filter(
        TicketAttachment.id == attachment_id,
        TicketAttachment.ticket_id == ticket.id,
    ).first()
    if not att or not Path(att.storage_path).exists():
        raise NotFoundError("Attachment")

    return FileResponse(path=att.storage_path, filename=att.file_name, media_type=att.content_type)
