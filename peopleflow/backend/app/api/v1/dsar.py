"""Data Subject Access Request (DSAR) privacy workflow endpoints."""

from datetime import datetime, timedelta, timezone
from typing import List
import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_current_user,
    get_user_permissions,
    require_permissions,
)
from app.core.config import settings
from app.core.database import get_db, transactional_session
from app.core.exceptions import ForbiddenError, NotFoundError, PeopleFlowError
from app.models.auth import Employee, Role, User
from app.models.dsar import DataSource, DsarRequest
from app.schemas.operations import (
    DataSourceOut,
    DsarCreate,
    DsarOut,
    DsarUpdateIn,
    DsarVerifyIdentityIn,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification

router = APIRouter(prefix="/dsar", tags=["DSAR Management"])


def _serialize_dsar(d: DsarRequest) -> DsarOut:
    return DsarOut(
        id=d.id,
        reference_number=d.reference_number,
        subject_employee_id=d.subject_employee_id,
        subject_name=d.subject_name,
        subject_email=d.subject_email,
        request_category=d.request_category,
        jurisdiction=d.jurisdiction,
        legal_deadline_days=d.legal_deadline_days,
        due_at=d.due_at,
        identity_verification_status=d.identity_verification_status,
        identity_verified_at=d.identity_verified_at,
        status=d.status,
        assigned_privacy_officer_id=d.assigned_privacy_officer_id,
        data_owner_ids=d.data_owner_ids or [],
        data_source_codes=d.data_source_codes or [],
        collected_summary=d.collected_summary,
        redaction_notes=d.redaction_notes,
        human_reviewed_at=d.human_reviewed_at,
        delivery_status=d.delivery_status,
        delivery_channel=d.delivery_channel,
        delivered_at=d.delivered_at,
        scope_details=d.scope_details,
        created_at=d.created_at,
    )


def _assert_dsar_read_access(dsar: DsarRequest, current_user: User, perms: set[str]) -> None:
    if "dsar:read_all" in perms:
        return
    is_owner = (
        dsar.submitted_by_user_id == current_user.id
        or (current_user.employee is not None and dsar.subject_employee_id == current_user.employee.id)
    )
    if not is_owner:
        raise ForbiddenError("DSAR records are strictly restricted to the data subject and authorized privacy staff.")


@router.get("/data-sources", response_model=List[DataSourceOut])
def list_data_sources(
    _current_user: User = Depends(require_permissions("dsar:submit")),
    db: Session = Depends(get_db),
):
    sources = db.query(DataSource).order_by(DataSource.id.asc()).all()
    return [DataSourceOut.model_validate(s) for s in sources]


@router.get("", response_model=List[DsarOut])
def list_dsars(
    current_user: User = Depends(require_permissions("dsar:read_own")),
    db: Session = Depends(get_db),
):
    """List DSAR requests. Non-privacy users see only their own requests."""
    perms = get_user_permissions(current_user)
    query = db.query(DsarRequest)
    if "dsar:read_all" not in perms:
        emp_id = current_user.employee.id if current_user.employee else -1
        query = query.filter(
            (DsarRequest.submitted_by_user_id == current_user.id)
            | (DsarRequest.subject_employee_id == emp_id)
        )
    items = query.order_by(DsarRequest.created_at.desc()).all()
    return [_serialize_dsar(d) for d in items]


@router.get("/{dsar_id}", response_model=DsarOut)
def get_dsar(
    dsar_id: int,
    current_user: User = Depends(require_permissions("dsar:read_own")),
    db: Session = Depends(get_db),
):
    dsar = db.query(DsarRequest).filter(DsarRequest.id == dsar_id).first()
    if not dsar:
        raise NotFoundError("DSAR Request")
    perms = get_user_permissions(current_user)
    _assert_dsar_read_access(dsar, current_user, perms)
    return _serialize_dsar(dsar)


@router.post("", response_model=DsarOut, status_code=status.HTTP_201_CREATED)
def submit_dsar(
    request: Request,
    payload: DsarCreate,
    current_user: User = Depends(require_permissions("dsar:submit")),
    db: Session = Depends(get_db),
):
    """Submit a Data Subject Access Request with configurable legal deadline and data owner routing."""
    now = datetime.now(timezone.utc)
    deadline_days = payload.legal_deadline_days or settings.DSAR_DEFAULT_DEADLINE_DAYS
    due_at = now + timedelta(days=deadline_days)
    ref_num = f"DSAR-{now.year}-{uuid.uuid4().hex[:6].upper()}"

    subject_emp = current_user.employee
    subject_name = payload.subject_name or current_user.full_name
    subject_email = payload.subject_email or current_user.email

    privacy_officer = (
        db.query(Employee)
        .join(User, Employee.user_id == User.id)
        .join(Role, User.role_id == Role.id)
        .filter(Role.code == "hr_manager")
        .first()
    )
    sources = db.query(DataSource).filter(DataSource.contains_pii.is_(True)).all()
    source_codes = [s.code for s in sources]
    owner_ids = sorted({s.owner_employee_id for s in sources if s.owner_employee_id})

    with transactional_session(db):
        dsar = DsarRequest(
            reference_number=ref_num,
            subject_employee_id=subject_emp.id if subject_emp else None,
            submitted_by_user_id=current_user.id,
            subject_name=subject_name,
            subject_email=subject_email,
            request_category=payload.request_category,
            jurisdiction=payload.jurisdiction,
            legal_deadline_days=deadline_days,
            due_at=due_at,
            identity_verification_status="Pending",
            status="Identity Verification",
            assigned_privacy_officer_id=privacy_officer.id if privacy_officer else None,
            data_owner_ids=owner_ids,
            data_source_codes=source_codes,
            scope_details=payload.scope_details.strip(),
        )
        db.add(dsar)
        db.flush()

        if privacy_officer:
            create_notification(
                db,
                user_id=privacy_officer.user_id,
                event_type="approval_required",
                title=f"New DSAR submitted: {ref_num}",
                message=f"DSAR ({payload.request_category}) submitted by {subject_name}. Identity verification required.",
                entity_type="dsar_request",
                entity_id=dsar.id,
            )

        record_audit_event(
            db,
            action="dsar.submitted",
            entity_type="dsar_request",
            entity_id=dsar.id,
            summary=f"Submitted DSAR {ref_num} ({payload.request_category}, deadline {deadline_days}d)",
            actor=current_user,
            details={"jurisdiction": payload.jurisdiction, "data_sources": source_codes},
            ip_address=get_client_ip(request),
        )

    db.refresh(dsar)
    return _serialize_dsar(dsar)


@router.post("/{dsar_id}/verify-identity", response_model=DsarOut)
def verify_dsar_identity(
    request: Request,
    dsar_id: int,
    payload: DsarVerifyIdentityIn,
    current_user: User = Depends(require_permissions("dsar:manage")),
    db: Session = Depends(get_db),
):
    """Record human verification of the data subject's identity."""
    dsar = db.query(DsarRequest).filter(DsarRequest.id == dsar_id).first()
    if not dsar:
        raise NotFoundError("DSAR Request")

    now = datetime.now(timezone.utc)
    with transactional_session(db):
        if payload.verified:
            dsar.identity_verification_status = "Verified"
            dsar.identity_verified_at = now
            dsar.identity_verified_by_user_id = current_user.id
            dsar.status = "Data Collection"
        else:
            dsar.identity_verification_status = "Failed"
            dsar.status = "Rejected"

        create_notification(
            db,
            user_id=dsar.submitted_by_user_id,
            event_type="status_update",
            title=f"DSAR identity check: {dsar.reference_number}",
            message=f"Identity verification status: {dsar.identity_verification_status}.",
            entity_type="dsar_request",
            entity_id=dsar.id,
        )
        record_audit_event(
            db,
            action="dsar.identity_verified",
            entity_type="dsar_request",
            entity_id=dsar.id,
            summary=f"DSAR {dsar.reference_number} identity marked {dsar.identity_verification_status}",
            actor=current_user,
            details={"notes": payload.notes},
            ip_address=get_client_ip(request),
        )

    db.refresh(dsar)
    return _serialize_dsar(dsar)


@router.patch("/{dsar_id}", response_model=DsarOut)
def update_dsar_processing(
    request: Request,
    dsar_id: int,
    payload: DsarUpdateIn,
    current_user: User = Depends(require_permissions("dsar:manage")),
    db: Session = Depends(get_db),
):
    """Update DSAR data collection, redaction notes, and mandatory human review."""
    dsar = db.query(DsarRequest).filter(DsarRequest.id == dsar_id).first()
    if not dsar:
        raise NotFoundError("DSAR Request")

    if dsar.identity_verification_status != "Verified" and payload.status not in {None, "Identity Verification", "Rejected"}:
        raise PeopleFlowError("Identity must be verified before advancing DSAR collection or review.")

    now = datetime.now(timezone.utc)
    with transactional_session(db):
        if payload.data_owner_ids is not None:
            dsar.data_owner_ids = payload.data_owner_ids
        if payload.data_source_codes is not None:
            dsar.data_source_codes = payload.data_source_codes
        if payload.collected_summary is not None:
            dsar.collected_summary = payload.collected_summary
        if payload.redaction_notes is not None:
            dsar.redaction_notes = payload.redaction_notes
        if payload.mark_human_reviewed:
            dsar.human_reviewed_by_user_id = current_user.id
            dsar.human_reviewed_at = now
        if payload.status is not None:
            if payload.status in {"Approved for Delivery", "Delivered", "Closed"} and not dsar.human_reviewed_at:
                raise PeopleFlowError("Human privacy review must be completed before approving or delivering DSAR data.")
            dsar.status = payload.status
        if payload.delivery_status is not None:
            dsar.delivery_status = payload.delivery_status
        if payload.delivery_channel is not None:
            dsar.delivery_channel = payload.delivery_channel

        record_audit_event(
            db,
            action="dsar.updated",
            entity_type="dsar_request",
            entity_id=dsar.id,
            summary=f"Updated DSAR {dsar.reference_number} (status: {dsar.status})",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(dsar)
    return _serialize_dsar(dsar)


@router.post("/{dsar_id}/deliver", response_model=DsarOut)
def deliver_dsar_package(
    request: Request,
    dsar_id: int,
    current_user: User = Depends(require_permissions("dsar:deliver")),
    db: Session = Depends(get_db),
):
    """Mark a human-reviewed, verified DSAR as securely delivered (never via public URLs)."""
    dsar = db.query(DsarRequest).filter(DsarRequest.id == dsar_id).first()
    if not dsar:
        raise NotFoundError("DSAR Request")
    if dsar.identity_verification_status != "Verified":
        raise PeopleFlowError("Cannot deliver DSAR without verified identity.")
    if not dsar.human_reviewed_at:
        raise PeopleFlowError("Cannot deliver DSAR before mandatory human privacy review and redaction check.")

    now = datetime.now(timezone.utc)
    with transactional_session(db):
        dsar.delivery_status = "Securely Delivered"
        dsar.delivery_channel = "Encrypted Portal Handover"
        dsar.delivered_at = now
        dsar.status = "Closed"

        create_notification(
            db,
            user_id=dsar.submitted_by_user_id,
            event_type="status_update",
            title=f"DSAR fulfilled: {dsar.reference_number}",
            message="Your DSAR package has passed privacy review and is available via authenticated portal handover.",
            entity_type="dsar_request",
            entity_id=dsar.id,
        )
        record_audit_event(
            db,
            action="dsar.delivered",
            entity_type="dsar_request",
            entity_id=dsar.id,
            summary=f"Securely fulfilled and closed DSAR {dsar.reference_number}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(dsar)
    return _serialize_dsar(dsar)
