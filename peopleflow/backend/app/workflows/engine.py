"""Reusable approval workflow engine with escalation, reminders, and multi-step routing."""

from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.auth import Department, Employee, Role, User
from app.models.requests import EmployeeRequest, Ticket
from app.models.workflows import Approval, Workflow, WorkflowStep
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification


def resolve_approver_for_step(
    db: Session,
    requester: Employee,
    step: Optional[WorkflowStep],
    fallback_department_code: Optional[str] = None,
) -> Optional[Employee]:
    """Identify the appropriate human approver based on workflow step rules."""
    if step:
        if step.approver_type == "reporting_manager" and requester.manager_id:
            mgr = db.query(Employee).filter(Employee.id == requester.manager_id).first()
            if mgr:
                return mgr

        if step.approver_role_code:
            role_emp = (
                db.query(Employee)
                .join(User, Employee.user_id == User.id)
                .join(Role, User.role_id == Role.id)
                .filter(Role.code == step.approver_role_code, User.is_active.is_(True))
                .order_by(Employee.id.asc())
                .first()
            )
            if role_emp and role_emp.id != requester.id:
                return role_emp

    # Fallback: reporting manager -> department head -> HR Manager -> Super Admin
    if requester.manager_id:
        mgr = db.query(Employee).filter(Employee.id == requester.manager_id).first()
        if mgr:
            return mgr

    if fallback_department_code:
        dept = db.query(Department).filter(Department.code == fallback_department_code).first()
        if dept and dept.head_employee_id and dept.head_employee_id != requester.id:
            head = db.query(Employee).filter(Employee.id == dept.head_employee_id).first()
            if head:
                return head

    for role_code in ("hr_manager", "department_manager", "super_admin"):
        emp = (
            db.query(Employee)
            .join(User, Employee.user_id == User.id)
            .join(Role, User.role_id == Role.id)
            .filter(Role.code == role_code, User.is_active.is_(True))
            .order_by(Employee.id.asc())
            .first()
        )
        if emp and emp.id != requester.id:
            return emp
    return None


def find_matching_workflow(db: Session, category: str, department_name: str) -> Optional[Workflow]:
    """Find active configured workflow for a request category."""
    wf = (
        db.query(Workflow)
        .filter(Workflow.request_category == category, Workflow.is_active.is_(True))
        .first()
    )
    if wf:
        return wf
    dept_code = department_name.upper() if department_name != "Learning and Development" else "LD"
    return (
        db.query(Workflow)
        .filter(Workflow.department_code == dept_code, Workflow.is_active.is_(True))
        .first()
    )


def initiate_ticket_approval(
    db: Session,
    *,
    ticket: Ticket,
    requester: Employee,
    category: str,
    department_code: str,
    actor: User,
) -> Optional[Approval]:
    """Create the initial Approval record for a ticket that requires human approval."""
    workflow = find_matching_workflow(db, category, department_code)
    first_step = workflow.steps[0] if (workflow and workflow.steps) else None
    approver = resolve_approver_for_step(db, requester, first_step, fallback_department_code=department_code)
    if not approver:
        return None

    sla_hours = first_step.sla_hours if first_step else (workflow.escalation_hours if workflow else 48)
    due_at = datetime.now(timezone.utc) + timedelta(hours=sla_hours)

    approval = Approval(
        workflow_id=workflow.id if workflow else None,
        workflow_step_id=first_step.id if first_step else None,
        entity_type="ticket",
        entity_id=ticket.id,
        ticket_id=ticket.id,
        requester_employee_id=requester.id,
        approver_employee_id=approver.id,
        step_order=first_step.step_order if first_step else 1,
        status="Pending",
        due_at=due_at,
    )
    db.add(approval)
    db.flush()

    ticket.status = "Pending Approval"
    if ticket.employee_request:
        ticket.employee_request.status = "Pending Approval"

    create_notification(
        db,
        user_id=approver.user_id,
        event_type="approval_required",
        title=f"Approval needed: {ticket.ticket_number}",
        message=(
            f"{requester.full_name} submitted '{ticket.title}' ({category}). "
            f"Please review and approve or reject by {due_at.strftime('%Y-%m-%d %H:%M UTC')}."
        ),
        entity_type="approval",
        entity_id=approval.id,
    )
    record_audit_event(
        db,
        action="approval.created",
        entity_type="approval",
        entity_id=approval.id,
        summary=f"Assigned approval for {ticket.ticket_number} to {approver.full_name}",
        actor=actor,
        details={"ticket_id": ticket.id, "step_order": approval.step_order},
    )
    return approval


def process_approval_decision(
    db: Session,
    *,
    approval: Approval,
    decision: str,  # Approved | Rejected
    actor: User,
    comments: Optional[str] = None,
    rejection_reason: Optional[str] = None,
) -> Approval:
    """Apply an approver decision, advance multi-step workflows if applicable, notify, and audit."""
    now = datetime.now(timezone.utc)
    approval.status = decision
    approval.comments = comments
    approval.decided_at = now

    ticket = approval.ticket
    requester = approval.requester

    if decision == "Rejected":
        approval.rejection_reason = rejection_reason or comments or "Rejected by approver"
        if ticket:
            ticket.status = "Rejected"
            ticket.resolution_notes = f"Rejected at approval step {approval.step_order}: {approval.rejection_reason}"
            if ticket.employee_request:
                ticket.employee_request.status = "Rejected"
        if requester:
            create_notification(
                db,
                user_id=requester.user_id,
                event_type="rejected",
                title=f"Request rejected: {ticket.ticket_number if ticket else approval.entity_id}",
                message=f"Your request was rejected. Reason: {approval.rejection_reason}",
                entity_type="ticket" if ticket else approval.entity_type,
                entity_id=ticket.id if ticket else approval.entity_id,
            )
        record_audit_event(
            db,
            action="approval.rejected",
            entity_type="approval",
            entity_id=approval.id,
            summary=f"Rejected approval #{approval.id}",
            actor=actor,
            details={"reason": approval.rejection_reason},
        )
        return approval

    # Check for a next workflow step
    next_step: Optional[WorkflowStep] = None
    if approval.workflow_id:
        next_step = (
            db.query(WorkflowStep)
            .filter(
                WorkflowStep.workflow_id == approval.workflow_id,
                WorkflowStep.step_order > approval.step_order,
            )
            .order_by(WorkflowStep.step_order.asc())
            .first()
        )

    if next_step and requester:
        next_approver = resolve_approver_for_step(db, requester, next_step)
        if next_approver and next_approver.id != approval.approver_employee_id:
            next_due = now + timedelta(hours=next_step.sla_hours)
            next_approval = Approval(
                workflow_id=approval.workflow_id,
                workflow_step_id=next_step.id,
                entity_type=approval.entity_type,
                entity_id=approval.entity_id,
                ticket_id=approval.ticket_id,
                requester_employee_id=approval.requester_employee_id,
                approver_employee_id=next_approver.id,
                step_order=next_step.step_order,
                status="Pending",
                due_at=next_due,
            )
            db.add(next_approval)
            db.flush()
            create_notification(
                db,
                user_id=next_approver.user_id,
                event_type="approval_required",
                title=f"Next-step approval needed: {ticket.ticket_number if ticket else approval.entity_id}",
                message=f"Step {next_step.step_order} ({next_step.step_name}) requires your approval.",
                entity_type="approval",
                entity_id=next_approval.id,
            )
            record_audit_event(
                db,
                action="approval.advanced",
                entity_type="approval",
                entity_id=approval.id,
                summary=f"Approved step {approval.step_order}; routed step {next_step.step_order} to {next_approver.full_name}",
                actor=actor,
            )
            return approval

    # Final approval reached -> move ticket to Approved (or Assigned if staff already assigned)
    if ticket:
        ticket.status = "Assigned" if ticket.assigned_to_employee_id else "Approved"
        if ticket.employee_request:
            ticket.employee_request.status = ticket.status
        if ticket.assigned_to:
            create_notification(
                db,
                user_id=ticket.assigned_to.user_id,
                event_type="approved",
                title=f"Approved for fulfillment: {ticket.ticket_number}",
                message=f"Ticket '{ticket.title}' has been approved and is ready for department fulfillment.",
                entity_type="ticket",
                entity_id=ticket.id,
            )

    if requester:
        create_notification(
            db,
            user_id=requester.user_id,
            event_type="approved",
            title=f"Request approved: {ticket.ticket_number if ticket else approval.entity_id}",
            message=f"Your request has been approved.{f' Comment: {comments}' if comments else ''}",
            entity_type="ticket" if ticket else approval.entity_type,
            entity_id=ticket.id if ticket else approval.entity_id,
        )

    record_audit_event(
        db,
        action="approval.approved",
        entity_type="approval",
        entity_id=approval.id,
        summary=f"Approved approval #{approval.id}",
        actor=actor,
        details={"comments": comments},
    )
    return approval


def run_approval_escalations_and_reminders(db: Session, actor: User) -> dict:
    """Check pending approvals for overdue SLA escalations and reminders."""
    now = datetime.now(timezone.utc)
    pending = db.query(Approval).filter(Approval.status == "Pending").all()
    reminded_count = 0
    escalated_count = 0

    for item in pending:
        due_at = item.due_at
        if due_at and due_at.tzinfo is None:
            due_at = due_at.replace(tzinfo=timezone.utc)
        if not due_at:
            continue

        # Send reminder within 6 hours of due time if not already sent
        if item.reminded_at is None and now >= (due_at - timedelta(hours=6)):
            if item.approver:
                create_notification(
                    db,
                    user_id=item.approver.user_id,
                    event_type="overdue",
                    title=f"Approval reminder: #{item.id}",
                    message="An approval assigned to you is approaching or past its SLA deadline.",
                    entity_type="approval",
                    entity_id=item.id,
                )
            item.reminded_at = now
            reminded_count += 1

        # Escalate if overdue and not escalated yet
        if item.escalated_at is None and now > due_at:
            item.escalated_at = now
            escalated_count += 1
            hr_mgr = (
                db.query(Employee)
                .join(User, Employee.user_id == User.id)
                .join(Role, User.role_id == Role.id)
                .filter(Role.code == "hr_manager")
                .first()
            )
            if hr_mgr and hr_mgr.id != item.approver_employee_id:
                create_notification(
                    db,
                    user_id=hr_mgr.user_id,
                    event_type="overdue",
                    title=f"Approval SLA breached: #{item.id}",
                    message=f"Pending approval #{item.id} exceeded its due timestamp and was flagged for escalation.",
                    entity_type="approval",
                    entity_id=item.id,
                )

    record_audit_event(
        db,
        action="approval.sla_sweep",
        entity_type="approval",
        entity_id="batch",
        summary=f"Approval SLA sweep: {reminded_count} reminders, {escalated_count} escalations",
        actor=actor,
    )
    return {"reminded": reminded_count, "escalated": escalated_count}
