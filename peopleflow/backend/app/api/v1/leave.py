"""Leave application, balances, holiday calendar, and manager approval endpoints."""

from datetime import datetime, timedelta, timezone
from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_current_employee,
    get_current_user,
    get_user_permissions,
    require_permissions,
)
from app.core.database import get_db, transactional_session
from app.core.exceptions import ForbiddenError, NotFoundError, PeopleFlowError
from app.models.auth import Employee, User
from app.models.leave import HolidayCalendar, LeaveBalance, LeaveRequest
from app.schemas.operations import (
    HolidayOut,
    LeaveBalanceOut,
    LeaveDecisionIn,
    LeaveRequestCreate,
    LeaveRequestOut,
)
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification
from app.workflows.engine import resolve_approver_for_step

router = APIRouter(prefix="/leave", tags=["Leave Management"])


def _count_business_days(start_date, end_date, holiday_dates: set) -> float:
    if end_date < start_date:
        raise PeopleFlowError("Leave end date cannot be before start date.")
    days = 0.0
    curr = start_date
    while curr <= end_date:
        if curr.weekday() < 5 and curr not in holiday_dates:
            days += 1.0
        curr += timedelta(days=1)
    return days


def _serialize_leave(lr: LeaveRequest) -> LeaveRequestOut:
    return LeaveRequestOut(
        id=lr.id,
        employee_id=lr.employee_id,
        employee_name=lr.employee.full_name if lr.employee else None,
        leave_type=lr.leave_type,
        start_date=lr.start_date,
        end_date=lr.end_date,
        total_days=lr.total_days,
        reason=lr.reason,
        status=lr.status,
        approver_employee_id=lr.approver_employee_id,
        approver_name=lr.approver.full_name if lr.approver else None,
        approval_comment=lr.approval_comment,
        decided_at=lr.decided_at,
        created_at=lr.created_at,
    )


@router.get("/balances", response_model=List[LeaveBalanceOut])
def get_my_leave_balances(
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    balances = (
        db.query(LeaveBalance)
        .filter(LeaveBalance.employee_id == employee.id)
        .order_by(LeaveBalance.year.desc(), LeaveBalance.leave_type.asc())
        .all()
    )
    return [
        LeaveBalanceOut(
            id=b.id,
            employee_id=b.employee_id,
            leave_type=b.leave_type,
            year=b.year,
            allocated_days=b.allocated_days,
            used_days=b.used_days,
            pending_days=b.pending_days,
            available_days=b.available_days,
        )
        for b in balances
    ]


@router.get("/holidays", response_model=List[HolidayOut])
def get_holiday_calendar(
    _current_user: User = Depends(require_permissions("leave:read_own")),
    db: Session = Depends(get_db),
):
    holidays = db.query(HolidayCalendar).order_by(HolidayCalendar.holiday_date.asc()).all()
    return [HolidayOut.model_validate(h) for h in holidays]


@router.get("", response_model=List[LeaveRequestOut])
def list_leave_requests(
    team: bool = False,
    current_user: User = Depends(get_current_user),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(current_user)
    query = db.query(LeaveRequest)
    if team and ("leave:read_team" in perms or "leave:manage" in perms):
        if "leave:manage" not in perms and "roles:manage" not in perms:
            report_ids = [
                e.id for e in db.query(Employee).filter(Employee.manager_id == employee.id).all()
            ]
            query = query.filter(
                (LeaveRequest.approver_employee_id == employee.id)
                | (LeaveRequest.employee_id.in_(report_ids + [employee.id]))
            )
    else:
        query = query.filter(LeaveRequest.employee_id == employee.id)

    items = query.order_by(LeaveRequest.created_at.desc()).all()
    return [_serialize_leave(lr) for lr in items]


@router.post("", response_model=LeaveRequestOut, status_code=status.HTTP_201_CREATED)
def apply_for_leave(
    request: Request,
    payload: LeaveRequestCreate,
    current_user: User = Depends(require_permissions("leave:apply")),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Apply for leave after validating working days and available balance."""
    holiday_dates = {h.holiday_date for h in db.query(HolidayCalendar).all()}
    total_days = _count_business_days(payload.start_date, payload.end_date, holiday_dates)
    if total_days <= 0:
        raise PeopleFlowError("Selected date range contains no working business days.")

    year = payload.start_date.year
    balance = (
        db.query(LeaveBalance)
        .filter(
            LeaveBalance.employee_id == employee.id,
            LeaveBalance.leave_type == payload.leave_type,
            LeaveBalance.year == year,
        )
        .first()
    )
    if not balance:
        raise PeopleFlowError(f"No configured {payload.leave_type} leave balance found for {year}.")
    if balance.available_days < total_days:
        raise PeopleFlowError(
            f"Insufficient {payload.leave_type} leave balance. Available: {balance.available_days}, requested: {total_days}."
        )

    approver = resolve_approver_for_step(db, employee, step=None, fallback_department_code="HR")

    with transactional_session(db):
        balance.pending_days += total_days
        lr = LeaveRequest(
            employee_id=employee.id,
            leave_type=payload.leave_type,
            start_date=payload.start_date,
            end_date=payload.end_date,
            total_days=total_days,
            reason=payload.reason.strip(),
            status="Pending Approval",
            approver_employee_id=approver.id if approver else None,
        )
        db.add(lr)
        db.flush()

        if approver:
            create_notification(
                db,
                user_id=approver.user_id,
                event_type="approval_required",
                title=f"Leave approval needed: {employee.full_name}",
                message=(
                    f"{employee.full_name} requested {total_days} day(s) of {payload.leave_type} leave "
                    f"({payload.start_date} to {payload.end_date})."
                ),
                entity_type="leave_request",
                entity_id=lr.id,
            )

        record_audit_event(
            db,
            action="leave.applied",
            entity_type="leave_request",
            entity_id=lr.id,
            summary=f"{employee.full_name} applied for {total_days}d {payload.leave_type} leave",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(lr)
    return _serialize_leave(lr)


@router.post("/{leave_id}/decide", response_model=LeaveRequestOut)
def decide_leave_request(
    request: Request,
    leave_id: int,
    payload: LeaveDecisionIn,
    current_user: User = Depends(require_permissions("leave:approve")),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Manager or HR decision on a pending leave request, updating balances atomically."""
    lr = db.query(LeaveRequest).filter(LeaveRequest.id == leave_id).first()
    if not lr:
        raise NotFoundError("Leave Request")

    perms = get_user_permissions(current_user)
    is_approver = lr.approver_employee_id == employee.id
    if not is_approver and "leave:manage" not in perms and "roles:manage" not in perms:
        raise ForbiddenError("Only the assigned manager or HR can decide this leave request.")

    if lr.status != "Pending Approval":
        raise PeopleFlowError(f"Leave request has already been decided ({lr.status}).")

    balance = (
        db.query(LeaveBalance)
        .filter(
            LeaveBalance.employee_id == lr.employee_id,
            LeaveBalance.leave_type == lr.leave_type,
            LeaveBalance.year == lr.start_date.year,
        )
        .first()
    )

    with transactional_session(db):
        lr.status = payload.decision
        lr.approval_comment = payload.comment
        lr.decided_at = datetime.now(timezone.utc)

        if balance:
            balance.pending_days = max(0.0, balance.pending_days - lr.total_days)
            if payload.decision == "Approved":
                balance.used_days += lr.total_days

        if lr.employee:
            create_notification(
                db,
                user_id=lr.employee.user_id,
                event_type="approved" if payload.decision == "Approved" else "rejected",
                title=f"Leave request {payload.decision.lower()}",
                message=(
                    f"Your {lr.leave_type} leave ({lr.start_date} to {lr.end_date}) was {payload.decision.lower()}."
                    f"{f' Comment: {payload.comment}' if payload.comment else ''}"
                ),
                entity_type="leave_request",
                entity_id=lr.id,
            )

        record_audit_event(
            db,
            action=f"leave.{payload.decision.lower()}",
            entity_type="leave_request",
            entity_id=lr.id,
            summary=f"{payload.decision} leave request #{lr.id}",
            actor=current_user,
            details={"comment": payload.comment},
            ip_address=get_client_ip(request),
        )

    db.refresh(lr)
    return _serialize_leave(lr)
