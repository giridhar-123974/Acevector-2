"""Smart Employee Request endpoints with AI classification, routing, and manual override."""

from datetime import datetime, timedelta, timezone
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.ai.classifier import (
    ALLOWED_DEPARTMENTS,
    ALLOWED_PRIORITIES,
    classify_employee_request,
    enforce_business_rules,
    ClassificationResult,
)
from app.api.deps import (
    get_client_ip,
    get_current_employee,
    get_current_user,
    get_user_permissions,
    require_permissions,
)
from app.core.database import get_db, transactional_session
from app.core.exceptions import ForbiddenError, NotFoundError, PeopleFlowError
from app.core.permissions import ROLE_DEPARTMENT_SCOPE
from app.models.auth import Department, Employee, User
from app.models.requests import EmployeeRequest, Ticket
from app.schemas.requests import (
    ClassificationOut,
    ClassificationPreviewRequest,
    EmployeeRequestOut,
    RequestReclassify,
    SmartRequestCreate,
    TicketAttachmentOut,
    TicketCommentOut,
    TicketOut,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification
from app.workflows.engine import initiate_ticket_approval

router = APIRouter(prefix="/requests", tags=["Smart Requests"])


def _dept_code_for_name(dept_name: str) -> str:
    if dept_name == "Learning and Development":
        return "LD"
    return dept_name.upper()


def serialize_ticket(ticket: Ticket, include_internal_comments: bool = True) -> TicketOut:
    comments = [
        TicketCommentOut(
            id=c.id,
            ticket_id=c.ticket_id,
            author_user_id=c.author_user_id,
            author_name=c.author.full_name if c.author else None,
            body=c.body,
            is_internal=c.is_internal,
            created_at=c.created_at,
        )
        for c in (ticket.comments or [])
        if include_internal_comments or not c.is_internal
    ]
    attachments = [TicketAttachmentOut.model_validate(a) for a in (ticket.attachments or [])]
    return TicketOut(
        id=ticket.id,
        ticket_number=ticket.ticket_number,
        request_id=ticket.request_id,
        employee_id=ticket.employee_id,
        employee_name=ticket.employee.full_name if ticket.employee else None,
        employee_code=ticket.employee.employee_code if ticket.employee else None,
        department_id=ticket.department_id,
        department_name=ticket.department.name if ticket.department else None,
        assigned_to_employee_id=ticket.assigned_to_employee_id,
        assigned_to_name=ticket.assigned_to.full_name if ticket.assigned_to else None,
        title=ticket.title,
        description=ticket.description,
        category=ticket.category,
        priority=ticket.priority,
        status=ticket.status,
        due_at=ticket.due_at,
        resolved_at=ticket.resolved_at,
        closed_at=ticket.closed_at,
        resolution_notes=ticket.resolution_notes,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
        comments=comments,
        attachments=attachments,
    )


def serialize_request(req: EmployeeRequest, include_internal_comments: bool = True) -> EmployeeRequestOut:
    return EmployeeRequestOut(
        id=req.id,
        request_number=req.request_number,
        employee_id=req.employee_id,
        employee_name=req.employee.full_name if req.employee else None,
        raw_message=req.raw_message,
        title=req.title,
        department_id=req.department_id,
        department_name=req.department.name if req.department else None,
        category=req.category,
        priority=req.priority,
        requires_approval=req.requires_approval,
        status=req.status,
        ai_classified_department=req.ai_classified_department,
        ai_classified_category=req.ai_classified_category,
        ai_confidence=req.ai_confidence,
        ai_reason=req.ai_reason,
        ai_provider_used=req.ai_provider_used,
        classification_json=req.classification_json,
        was_manually_corrected=req.was_manually_corrected,
        manual_correction_reason=req.manual_correction_reason,
        created_at=req.created_at,
        updated_at=req.updated_at,
        ticket=serialize_ticket(req.ticket, include_internal_comments=include_internal_comments) if req.ticket else None,
    )


def _derive_title(message: str, category: str) -> str:
    clean = " ".join(message.strip().split())
    if len(clean) <= 85:
        return clean
    return f"{category}: {clean[:72]}..."


@router.post("/classify-preview", response_model=ClassificationOut)
def preview_classification(
    payload: ClassificationPreviewRequest,
    _current_user: User = Depends(require_permissions("requests:create")),
):
    """Preview AI request classification without persisting a request."""
    result = classify_employee_request(payload.message)
    return ClassificationOut(**result.to_dict())


@router.post("", response_model=EmployeeRequestOut, status_code=status.HTTP_201_CREATED)
def create_smart_request(
    request: Request,
    payload: SmartRequestCreate,
    current_user: User = Depends(require_permissions("requests:create")),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Submit a natural-language request, classify it, generate a ticket, and trigger workflow/notifications."""
    classified = classify_employee_request(payload.message)

    final_dept_name = classified.department
    final_priority = classified.priority
    was_corrected = False
    correction_reason = None

    if payload.department_override:
        if payload.department_override not in ALLOWED_DEPARTMENTS:
            raise PeopleFlowError("Unsupported department override.")
        if payload.department_override != classified.department:
            was_corrected = True
            correction_reason = "User specified department override on submission"
        final_dept_name = payload.department_override

    if payload.priority_override:
        if payload.priority_override not in ALLOWED_PRIORITIES:
            raise PeopleFlowError("Unsupported priority override.")
        final_priority = payload.priority_override

    dept = db.query(Department).filter(
        (Department.name == final_dept_name) | (Department.code == _dept_code_for_name(final_dept_name))
    ).first()
    if not dept:
        dept = db.query(Department).filter(Department.code == "HR").first()
    if not dept:
        raise NotFoundError("Target Department")

    now = datetime.now(timezone.utc)
    suffix = uuid.uuid4().hex[:6].upper()
    req_number = f"REQ-{now.year}-{suffix}"
    tck_number = f"TCK-{now.year}-{suffix}"
    title = payload.title.strip() if payload.title else _derive_title(payload.message, classified.category)

    with transactional_session(db):
        emp_req = EmployeeRequest(
            request_number=req_number,
            employee_id=employee.id,
            raw_message=payload.message.strip(),
            title=title,
            department_id=dept.id,
            category=classified.category,
            priority=final_priority,
            requires_approval=classified.requires_approval,
            status="Submitted",
            ai_classified_department=classified.department,
            ai_classified_category=classified.category,
            ai_confidence=classified.confidence,
            ai_reason=classified.reason,
            ai_provider_used=classified.provider_used,
            classification_json=classified.to_dict(),
            was_manually_corrected=was_corrected,
            manual_correction_reason=correction_reason,
            is_auto_eligible=True,
        )
        db.add(emp_req)
        db.flush()

        assignee_id = dept.head_employee_id if dept.head_employee_id != employee.id else None
        initial_status = "Assigned" if assignee_id else "Submitted"
        due_at = now + timedelta(hours=dept.sla_hours)

        ticket = Ticket(
            ticket_number=tck_number,
            request_id=emp_req.id,
            employee_id=employee.id,
            department_id=dept.id,
            assigned_to_employee_id=assignee_id,
            title=title,
            description=payload.message.strip(),
            category=classified.category,
            priority=final_priority,
            status=initial_status,
            due_at=due_at,
        )
        db.add(ticket)
        db.flush()

        if classified.requires_approval:
            initiate_ticket_approval(
                db,
                ticket=ticket,
                requester=employee,
                category=classified.category,
                department_code=dept.code,
                actor=current_user,
            )
        else:
            emp_req.status = initial_status
            if assignee_id:
                assignee = db.query(Employee).filter(Employee.id == assignee_id).first()
                if assignee:
                    create_notification(
                        db,
                        user_id=assignee.user_id,
                        event_type="assignment",
                        title=f"New {dept.name} ticket: {ticket.ticket_number}",
                        message=f"{employee.full_name} submitted '{ticket.title}' ({ticket.priority} priority).",
                        entity_type="ticket",
                        entity_id=ticket.id,
                    )

        create_notification(
            db,
            user_id=current_user.id,
            event_type="status_update",
            title=f"Request received: {ticket.ticket_number}",
            message=f"Routed to {dept.name} ({classified.category}). Current status: {ticket.status}.",
            entity_type="ticket",
            entity_id=ticket.id,
        )

        record_audit_event(
            db,
            action="request.created",
            entity_type="employee_request",
            entity_id=emp_req.id,
            summary=f"Created {emp_req.request_number} -> {ticket.ticket_number} ({dept.name} / {classified.category})",
            actor=current_user,
            details={"ticket_number": ticket.ticket_number, "requires_approval": classified.requires_approval},
            ip_address=get_client_ip(request),
        )

    db.refresh(emp_req)
    return serialize_request(emp_req, include_internal_comments=False)


@router.get("", response_model=List[EmployeeRequestOut])
def list_requests(
    mine_only: bool = Query(default=False),
    department_id: Optional[int] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List requests visible to the current user based on RBAC scope."""
    perms = get_user_permissions(current_user)
    emp = current_user.employee
    query = db.query(EmployeeRequest)

    if mine_only or ("requests:read_all" not in perms and "requests:read_department" not in perms):
        if not emp:
            return []
        query = query.filter(EmployeeRequest.employee_id == emp.id)
    elif "requests:read_all" not in perms:
        role_code = current_user.role.code if current_user.role else ""
        allowed_depts = ROLE_DEPARTMENT_SCOPE.get(role_code, [])
        dept_ids = [
            d.id for d in db.query(Department).filter(Department.name.in_(allowed_depts)).all()
        ]
        if emp:
            dept_ids.append(emp.department_id)
        query = query.filter(
            (EmployeeRequest.department_id.in_(dept_ids)) | (EmployeeRequest.employee_id == (emp.id if emp else -1))
        )

    if department_id is not None:
        query = query.filter(EmployeeRequest.department_id == department_id)
    if status_filter:
        query = query.filter(EmployeeRequest.status == status_filter)

    items = query.order_by(EmployeeRequest.created_at.desc()).offset(skip).limit(limit).all()
    include_internal = "tickets:update" in perms
    return [serialize_request(item, include_internal_comments=include_internal) for item in items]


@router.get("/{request_id}", response_model=EmployeeRequestOut)
def get_request(
    request_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    req = db.query(EmployeeRequest).filter(EmployeeRequest.id == request_id).first()
    if not req:
        raise NotFoundError("Request")

    perms = get_user_permissions(current_user)
    emp = current_user.employee
    is_owner = emp is not None and req.employee_id == emp.id
    if not is_owner and "requests:read_all" not in perms:
        if "requests:read_department" not in perms:
            raise ForbiddenError("You cannot view another employee's request.")
        role_code = current_user.role.code if current_user.role else ""
        allowed_depts = ROLE_DEPARTMENT_SCOPE.get(role_code, [])
        if req.department and req.department.name not in allowed_depts and (not emp or req.department_id != emp.department_id):
            raise ForbiddenError("This request belongs to another department.")

    return serialize_request(req, include_internal_comments="tickets:update" in perms)


@router.post("/{request_id}/reclassify", response_model=EmployeeRequestOut)
def reclassify_request(
    request: Request,
    request_id: int,
    payload: RequestReclassify,
    current_user: User = Depends(require_permissions("requests:classify_override")),
    db: Session = Depends(get_db),
):
    """Manually correct AI classification and re-route the linked ticket."""
    req = db.query(EmployeeRequest).filter(EmployeeRequest.id == request_id).first()
    if not req:
        raise NotFoundError("Request")

    if payload.department not in ALLOWED_DEPARTMENTS:
        raise PeopleFlowError(f"Department must be one of: {', '.join(sorted(ALLOWED_DEPARTMENTS))}")

    dept = db.query(Department).filter(
        (Department.name == payload.department) | (Department.code == _dept_code_for_name(payload.department))
    ).first()
    if not dept:
        raise NotFoundError("Department")

    validated = enforce_business_rules(
        ClassificationResult(
            department=dept.name,
            category=payload.category or req.category,
            priority=payload.priority or req.priority,
            requires_approval=payload.requires_approval if payload.requires_approval is not None else req.requires_approval,
            reason=payload.reason,
            confidence=1.0,
            provider_used="manual_override",
        )
    )

    with transactional_session(db):
        old_dept_name = req.department.name if req.department else "Unknown"
        req.department_id = dept.id
        req.category = validated.category
        req.priority = validated.priority
        req.requires_approval = validated.requires_approval
        req.was_manually_corrected = True
        req.manual_correction_reason = payload.reason

        if req.ticket:
            req.ticket.department_id = dept.id
            req.ticket.category = validated.category
            req.ticket.priority = validated.priority
            req.ticket.assigned_to_employee_id = dept.head_employee_id

        if req.employee:
            create_notification(
                db,
                user_id=req.employee.user_id,
                event_type="status_update",
                title=f"Request re-routed: {req.request_number}",
                message=f"Your request was re-routed from {old_dept_name} to {dept.name}. Reason: {payload.reason}",
                entity_type="ticket" if req.ticket else "employee_request",
                entity_id=req.ticket.id if req.ticket else req.id,
            )

        record_audit_event(
            db,
            action="request.reclassified",
            entity_type="employee_request",
            entity_id=req.id,
            summary=f"Manually reclassified {req.request_number} from {old_dept_name} to {dept.name}",
            actor=current_user,
            details={"reason": payload.reason, "new_category": validated.category},
            ip_address=get_client_ip(request),
        )

    db.refresh(req)
    return serialize_request(req, include_internal_comments=True)
