"""Configurable approval workflow management endpoints."""

from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_any_permission, require_permissions
from app.core.database import get_db, transactional_session
from app.core.exceptions import ConflictError
from app.models.auth import User
from app.models.workflows import Workflow, WorkflowStep
from app.schemas.operations import WorkflowCreate, WorkflowOut
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/workflows", tags=["Workflows"])


@router.get("", response_model=List[WorkflowOut])
def list_workflows(
    _current_user: User = Depends(require_any_permission("workflows:read", "workflows:manage")),
    db: Session = Depends(get_db),
):
    workflows = db.query(Workflow).order_by(Workflow.id.asc()).all()
    return [WorkflowOut.model_validate(w) for w in workflows]


@router.post("", response_model=WorkflowOut, status_code=status.HTTP_201_CREATED)
def create_workflow(
    request: Request,
    payload: WorkflowCreate,
    current_user: User = Depends(require_permissions("workflows:manage")),
    db: Session = Depends(get_db),
):
    code_upper = payload.code.upper().strip()
    if db.query(Workflow).filter(Workflow.code == code_upper).first():
        raise ConflictError("Workflow code already exists.")

    with transactional_session(db):
        wf = Workflow(
            code=code_upper,
            name=payload.name,
            request_category=payload.request_category,
            department_code=payload.department_code,
            description=payload.description,
            requires_approval=payload.requires_approval,
            escalation_hours=payload.escalation_hours,
            reminder_hours=payload.reminder_hours,
        )
        db.add(wf)
        db.flush()

        for step in payload.steps:
            db.add(
                WorkflowStep(
                    workflow_id=wf.id,
                    step_order=step.step_order,
                    step_name=step.step_name,
                    approver_type=step.approver_type,
                    approver_role_code=step.approver_role_code,
                    sla_hours=step.sla_hours,
                    allow_ai_auto_approve=False,
                )
            )

        record_audit_event(
            db,
            action="workflow.created",
            entity_type="workflow",
            entity_id=wf.id,
            summary=f"Created workflow {wf.name} ({wf.code})",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(wf)
    return WorkflowOut.model_validate(wf)
