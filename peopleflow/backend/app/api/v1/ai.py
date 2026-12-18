"""Unified AI endpoints: request classification, conversational assistant, progress summary, and ProblemRadar."""

from typing import Optional

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.ai.classifier import classify_employee_request
from app.ai.problem_radar import analyze_operational_problems
from app.ai.provider import ai_client
from app.ai.rag import answer_policy_question
from app.api.deps import get_current_employee, get_current_user, require_permissions
from app.api.v1.requests import create_smart_request
from app.core.database import get_db
from app.core.exceptions import NotFoundError
from app.models.auth import Employee, User
from app.models.tasks import Task
from app.schemas.requests import SmartRequestCreate

router = APIRouter(prefix="/ai", tags=["AI Intelligence"])


class ClassifyIn(BaseModel):
    message: str = Field(min_length=2, max_length=4000)


class AssistantIn(BaseModel):
    message: str = Field(min_length=2, max_length=4000)
    auto_create_request: bool = False


class SummarizeProgressIn(BaseModel):
    task_id: Optional[int] = None
    department_id: Optional[int] = None


@router.post("/classify-request")
def ai_classify_request(
    payload: ClassifyIn,
    _current_user: User = Depends(require_permissions("requests:create")),
):
    """Classify a natural language message into structured JSON routing metadata."""
    res = classify_employee_request(payload.message)
    return {
        "intent": res.category.lower().replace(" ", "_"),
        "department": res.department,
        "category": res.category,
        "priority": res.priority.lower(),
        "requires_approval": res.requires_approval,
        "summary": res.reason,
        "confidence": res.confidence,
        "provider_used": res.provider_used,
    }


@router.post("/assistant")
def ai_company_assistant(
    request: Request,
    payload: AssistantIn,
    current_user: User = Depends(require_permissions("requests:create")),
    employee: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    """Conversational AI assistant that distinguishes policy Q&A vs actionable service requests."""
    msg = payload.message.strip()
    lower = msg.lower()

    # Detect vague messages requiring clarification before creating a ticket
    if len(msg.split()) <= 2 and not lower.startswith("/"):
        return {
            "mode": "clarification_needed",
            "reply": (
                "Could you share a bit more detail? For example, specify what equipment/access you need, "
                "which system has an issue, or which company policy you'd like to check."
            ),
            "needs_more_info": True,
            "classification": None,
            "policy_answer": None,
            "created_request": None,
        }

    is_question = (
        msg.endswith("?")
        or lower.startswith(("what ", "how ", "who ", "when ", "where ", "can i ", "policy"))
    )

    if is_question:
        rag = answer_policy_question(db, msg)
        if rag["answered"]:
            return {
                "mode": "policy_answer",
                "reply": rag["answer"],
                "needs_more_info": False,
                "classification": None,
                "policy_answer": rag,
                "created_request": None,
            }

    classification = classify_employee_request(msg)
    created_req = None
    if payload.auto_create_request:
        created_req = create_smart_request(
            request=request,
            payload=SmartRequestCreate(message=msg),
            current_user=current_user,
            employee=employee,
            db=db,
        )

    return {
        "mode": "request_created" if created_req else "request_ready",
        "reply": (
            f"Classified for {classification.department} ({classification.category}, {classification.priority} priority). "
            + (
                f"Created ticket {created_req.ticket.ticket_number}."
                if created_req and created_req.ticket
                else "Click 'Confirm & Submit Request' to route this to the department."
            )
        ),
        "needs_more_info": False,
        "classification": classification.to_dict(),
        "policy_answer": None,
        "created_request": created_req.model_dump() if created_req else None,
    }


@router.post("/summarize-progress")
def ai_summarize_progress(
    payload: SummarizeProgressIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a concise progress & blocker summary from actual database task records."""
    query = db.query(Task).filter(Task.deleted_at.is_(None))
    if payload.task_id is not None:
        query = query.filter(Task.id == payload.task_id)
    elif payload.department_id is not None:
        query = query.filter(Task.department_id == payload.department_id)
    elif current_user.employee:
        query = query.filter(Task.assigned_to_employee_id == current_user.employee.id)

    tasks = query.all()
    if not tasks:
        if payload.task_id is not None:
            raise NotFoundError("Task")
        return {"summary": "No active tasks found for the selected scope.", "task_count": 0}

    completed = sum(1 for t in tasks if t.status == "Completed")
    blocked = [t for t in tasks if t.status == "Blocked"]
    in_review = [t for t in tasks if t.status == "Submitted for Review"]
    avg_progress = round(sum(t.progress_percent for t in tasks) / len(tasks), 1)

    deterministic_summary = (
        f"Across {len(tasks)} task(s): average progress is {avg_progress}%, "
        f"{completed} completed, {len(in_review)} awaiting review, and {len(blocked)} blocked."
    )
    if blocked:
        deterministic_summary += " Active blockers: " + "; ".join(
            f"{t.task_number} ({t.blocker_reason or 'Blocked'})" for t in blocked[:3]
        )

    if ai_client.is_live_llm_configured:
        llm_sum = ai_client.complete_text(
            "Summarize operational task progress concisely using only the provided facts.",
            deterministic_summary,
        )
        if llm_sum:
            deterministic_summary = llm_sum.strip()

    return {
        "task_count": len(tasks),
        "avg_progress_percent": avg_progress,
        "completed_count": completed,
        "blocked_count": len(blocked),
        "in_review_count": len(in_review),
        "summary": deterministic_summary,
    }


@router.get("/problem-radar")
def get_problem_radar(
    _current_user: User = Depends(require_permissions("problem_radar:read")),
    db: Session = Depends(get_db),
):
    """Return AI ProblemRadar operational bottlenecks and recurring issue clusters."""
    return analyze_operational_problems(db)
