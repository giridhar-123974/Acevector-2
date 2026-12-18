"""Read-only synthetic payroll support, queries, and employee document requests."""

from datetime import datetime, timezone
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_current_employee,
    get_current_user,
    get_user_permissions,
    require_permissions,
)
from app.core.database import get_db, transactional_session
from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.auth import Employee, User
from app.models.payroll import (
    EmployeeDocumentRequest,
    PayrollCalendarEvent,
    PayrollQuery,
    PayrollRecord,
)
from app.schemas.operations import (
    DocumentRequestCreate,
    DocumentRequestOut,
    DocumentRequestUpdate,
    PayrollCalendarEventOut,
    PayrollQueryCreate,
    PayrollQueryOut,
    PayrollQueryUpdate,
    PayrollRecordOut,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification

router = APIRouter(prefix="/payroll", tags=["Payroll & Employee Documents"])


@router.get("/calendar", response_model=List[PayrollCalendarEventOut])
def get_payroll_calendar(
    _current_user: User = Depends(require_permissions("payroll:read_own")),
    db: Session = Depends(get_db),
):
    events = db.query(PayrollCalendarEvent).order_by(PayrollCalendarEvent.pay_period.desc()).all()
    return [PayrollCalendarEventOut.model_validate(e) for e in events]


@router.get("/payslips", response_model=List[PayrollRecordOut])
def get_payslips(
    employee_id: Optional[int] = Query(default=None),
    current_user: User = Depends(require_permissions("payroll:read_own")),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """View read-only synthetic payslips. Strictly enforces owner or Finance/Payroll authorization."""
    perms = get_user_permissions(current_user)
    target_emp_id = employee.id
    if employee_id is not None and employee_id != employee.id:
        if "payroll:read_all" not in perms:
            raise ForbiddenError("You are not authorized to view another employee's salary or payslips.")
        target_emp_id = employee_id

    records = (
        db.query(PayrollRecord)
        .filter(PayrollRecord.employee_id == target_emp_id)
        .order_by(PayrollRecord.pay_period.desc())
        .all()
    )
    return [PayrollRecordOut.model_validate(r) for r in records]


@router.get("/queries", response_model=List[PayrollQueryOut])
def list_payroll_queries(
    current_user: User = Depends(require_permissions("payroll:read_own")),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(current_user)
    query = db.query(PayrollQuery)
    if "payroll:manage_queries" not in perms:
        query = query.filter(PayrollQuery.employee_id == employee.id)
    items = query.order_by(PayrollQuery.created_at.desc()).all()
    return [
        PayrollQueryOut(
            id=q.id,
            query_number=q.query_number,
            employee_id=q.employee_id,
            employee_name=q.employee.full_name if q.employee else None,
            query_type=q.query_type,
            pay_period=q.pay_period,
            subject=q.subject,
            description=q.description,
            amount=q.amount,
            status=q.status,
            resolution_notes=q.resolution_notes,
            created_at=q.created_at,
            resolved_at=q.resolved_at,
        )
        for q in items
    ]


@router.post("/queries", response_model=PayrollQueryOut, status_code=status.HTTP_201_CREATED)
def submit_payroll_query(
    request: Request,
    payload: PayrollQueryCreate,
    current_user: User = Depends(require_permissions("payroll:read_own")),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    q_num = f"PAY-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:6].upper()}"
    with transactional_session(db):
        pq = PayrollQuery(
            query_number=q_num,
            employee_id=employee.id,
            query_type=payload.query_type,
            pay_period=payload.pay_period,
            subject=payload.subject.strip(),
            description=payload.description.strip(),
            amount=payload.amount,
            status="Submitted",
        )
        db.add(pq)
        db.flush()
        record_audit_event(
            db,
            action="payroll_query.created",
            entity_type="payroll_query",
            entity_id=pq.id,
            summary=f"Submitted payroll query {q_num} ({payload.query_type})",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(pq)
    return PayrollQueryOut(
        id=pq.id,
        query_number=pq.query_number,
        employee_id=pq.employee_id,
        employee_name=employee.full_name,
        query_type=pq.query_type,
        pay_period=pq.pay_period,
        subject=pq.subject,
        description=pq.description,
        amount=pq.amount,
        status=pq.status,
        resolution_notes=pq.resolution_notes,
        created_at=pq.created_at,
        resolved_at=pq.resolved_at,
    )


@router.patch("/queries/{query_id}", response_model=PayrollQueryOut)
def update_payroll_query(
    request: Request,
    query_id: int,
    payload: PayrollQueryUpdate,
    current_user: User = Depends(require_permissions("payroll:manage_queries")),
    db: Session = Depends(get_db),
):
    pq = db.query(PayrollQuery).filter(PayrollQuery.id == query_id).first()
    if not pq:
        raise NotFoundError("Payroll Query")

    now = datetime.now(timezone.utc)
    with transactional_session(db):
        pq.status = payload.status
        if payload.resolution_notes is not None:
            pq.resolution_notes = payload.resolution_notes
        if payload.status in {"Resolved", "Closed"} and not pq.resolved_at:
            pq.resolved_at = now
        if pq.employee:
            create_notification(
                db,
                user_id=pq.employee.user_id,
                event_type="status_update",
                title=f"Payroll query updated: {pq.query_number}",
                message=f"Status is now {pq.status}.",
                entity_type="payroll_query",
                entity_id=pq.id,
            )
        record_audit_event(
            db,
            action="payroll_query.updated",
            entity_type="payroll_query",
            entity_id=pq.id,
            summary=f"Updated payroll query {pq.query_number} to {pq.status}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(pq)
    return PayrollQueryOut(
        id=pq.id,
        query_number=pq.query_number,
        employee_id=pq.employee_id,
        employee_name=pq.employee.full_name if pq.employee else None,
        query_type=pq.query_type,
        pay_period=pq.pay_period,
        subject=pq.subject,
        description=pq.description,
        amount=pq.amount,
        status=pq.status,
        resolution_notes=pq.resolution_notes,
        created_at=pq.created_at,
        resolved_at=pq.resolved_at,
    )


@router.get("/documents", response_model=List[DocumentRequestOut])
def list_document_requests(
    current_user: User = Depends(require_permissions("documents:request_own")),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(current_user)
    query = db.query(EmployeeDocumentRequest)
    if "documents:manage" not in perms:
        query = query.filter(EmployeeDocumentRequest.employee_id == employee.id)
    docs = query.order_by(EmployeeDocumentRequest.created_at.desc()).all()
    return [
        DocumentRequestOut(
            id=d.id,
            request_number=d.request_number,
            employee_id=d.employee_id,
            employee_name=d.employee.full_name if d.employee else None,
            document_type=d.document_type,
            purpose=d.purpose,
            status=d.status,
            issued_document_ref=d.issued_document_ref,
            issued_at=d.issued_at,
            created_at=d.created_at,
        )
        for d in docs
    ]


@router.post("/documents", response_model=DocumentRequestOut, status_code=status.HTTP_201_CREATED)
def request_employee_document(
    request: Request,
    payload: DocumentRequestCreate,
    current_user: User = Depends(require_permissions("documents:request_own")),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    req_num = f"DOC-{datetime.now(timezone.utc).year}-{uuid.uuid4().hex[:6].upper()}"
    with transactional_session(db):
        doc_req = EmployeeDocumentRequest(
            request_number=req_num,
            employee_id=employee.id,
            document_type=payload.document_type,
            purpose=payload.purpose,
            status="Requested",
        )
        db.add(doc_req)
        db.flush()
        record_audit_event(
            db,
            action="document_request.created",
            entity_type="employee_document_request",
            entity_id=doc_req.id,
            summary=f"Requested {payload.document_type} ({req_num})",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(doc_req)
    return DocumentRequestOut(
        id=doc_req.id,
        request_number=doc_req.request_number,
        employee_id=doc_req.employee_id,
        employee_name=employee.full_name,
        document_type=doc_req.document_type,
        purpose=doc_req.purpose,
        status=doc_req.status,
        issued_document_ref=doc_req.issued_document_ref,
        issued_at=doc_req.issued_at,
        created_at=doc_req.created_at,
    )


@router.patch("/documents/{doc_id}", response_model=DocumentRequestOut)
def update_document_request(
    request: Request,
    doc_id: int,
    payload: DocumentRequestUpdate,
    current_user: User = Depends(require_permissions("documents:manage")),
    db: Session = Depends(get_db),
):
    doc_req = db.query(EmployeeDocumentRequest).filter(EmployeeDocumentRequest.id == doc_id).first()
    if not doc_req:
        raise NotFoundError("Document Request")

    now = datetime.now(timezone.utc)
    with transactional_session(db):
        doc_req.status = payload.status
        doc_req.reviewed_by_user_id = current_user.id
        if payload.issued_document_ref:
            doc_req.issued_document_ref = payload.issued_document_ref
        elif payload.status == "Issued" and not doc_req.issued_document_ref:
            doc_req.issued_document_ref = f"ISSUED-{doc_req.request_number}"
        if payload.status == "Issued":
            doc_req.issued_at = now
        if doc_req.employee:
            create_notification(
                db,
                user_id=doc_req.employee.user_id,
                event_type="status_update",
                title=f"Document request {payload.status.lower()}: {doc_req.request_number}",
                message=f"Your {doc_req.document_type.replace('_', ' ')} request status is now {payload.status}.",
                entity_type="employee_document_request",
                entity_id=doc_req.id,
            )
        record_audit_event(
            db,
            action="document_request.updated",
            entity_type="employee_document_request",
            entity_id=doc_req.id,
            summary=f"Updated document request {doc_req.request_number} to {payload.status}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(doc_req)
    return DocumentRequestOut(
        id=doc_req.id,
        request_number=doc_req.request_number,
        employee_id=doc_req.employee_id,
        employee_name=doc_req.employee.full_name if doc_req.employee else None,
        document_type=doc_req.document_type,
        purpose=doc_req.purpose,
        status=doc_req.status,
        issued_document_ref=doc_req.issued_document_ref,
        issued_at=doc_req.issued_at,
        created_at=doc_req.created_at,
    )
