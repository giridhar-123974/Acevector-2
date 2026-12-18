"""Approval queue, decisions, and SLA escalation endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import (
    get_client_ip,
    get_current_user,
    get_user_permissions,
    require_permissions,
)
from app.core.database import get_db, transactional_session
from app.core.exceptions import ForbiddenError, NotFoundError, PeopleFlowError
from app.models.auth import User
from app.models.workflows import Approval
from app.schemas.operations import ApprovalDecisionIn, ApprovalOut
from app.workflows.engine import process_approval_decision, run_approval_escalations_and_reminders

router = APIRouter(prefix="/approvals", tags=["Approvals"])


def _serialize_approval(app_rec: Approval) -> ApprovalOut:
    return ApprovalOut(
        id=app_rec.id,
        entity_type=app_rec.entity_type,
        entity_id=app_rec.entity_id,
        ticket_id=app_rec.ticket_id,
        ticket_number=app_rec.ticket.ticket_number if app_rec.ticket else None,
        ticket_title=app_rec.ticket.title if app_rec.ticket else None,
        requester_employee_id=app_rec.requester_employee_id,
        requester_name=app_rec.requester.full_name if app_rec.requester else None,
        approver_employee_id=app_rec.approver_employee_id,
        approver_name=app_rec.approver.full_name if app_rec.approver else None,
        step_order=app_rec.step_order,
        status=app_rec.status,
        comments=app_rec.comments,
        rejection_reason=app_rec.rejection_reason,
        due_at=app_rec.due_at,
        escalated_at=app_rec.escalated_at,
        decided_at=app_rec.decided_at,
        created_at=app_rec.created_at,
    )


@router.get("", response_model=List[ApprovalOut])
def list_approvals(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(require_permissions("approvals:read_assigned")),
    db: Session = Depends(get_db),
):
    """List approvals assigned to the current approver, or all approvals for Super Admin / HR Manager."""
    perms = get_user_permissions(current_user)
    query = db.query(Approval)
    if "roles:manage" not in perms and current_user.role.code != "hr_manager":
        if not current_user.employee:
            return []
        query = query.filter(Approval.approver_employee_id == current_user.employee.id)

    if status_filter:
        query = query.filter(Approval.status == status_filter)
    items = query.order_by(Approval.created_at.desc()).all()
    return [_serialize_approval(a) for a in items]


@router.post("/{approval_id}/decide", response_model=ApprovalOut)
def decide_approval(
    request: Request,
    approval_id: int,
    payload: ApprovalDecisionIn,
    current_user: User = Depends(require_permissions("approvals:decide")),
    db: Session = Depends(get_db),
):
    """Approve or reject an assigned workflow approval step."""
    approval = db.query(Approval).filter(Approval.id == approval_id).first()
    if not approval:
        raise NotFoundError("Approval")

    perms = get_user_permissions(current_user)
    is_assigned = current_user.employee is not None and approval.approver_employee_id == current_user.employee.id
    if not is_assigned and "roles:manage" not in perms:
        raise ForbiddenError("Only the assigned approver or Super Admin can decide this approval.")

    if approval.status != "Pending":
        raise PeopleFlowError(f"Approval has already been decided ({approval.status}).")

    with transactional_session(db):
        process_approval_decision(
            db,
            approval=approval,
            decision=payload.decision,
            actor=current_user,
            comments=payload.comments,
            rejection_reason=payload.rejection_reason,
        )

    db.refresh(approval)
    return _serialize_approval(approval)


@router.post("/sla-sweep")
def trigger_sla_sweep(
    current_user: User = Depends(require_permissions("workflows:manage")),
    db: Session = Depends(get_db),
):
    """Run escalation and reminder checks across pending approvals."""
    with transactional_session(db):
        result = run_approval_escalations_and_reminders(db, current_user)
    return result
