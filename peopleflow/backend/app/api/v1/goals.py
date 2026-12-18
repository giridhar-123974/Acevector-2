"""Performance, role-specific goals, training progress, and developmental feedback endpoints."""

from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, Field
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
from app.models.performance import EmployeeGoal, PerformanceFeedback, PerformanceReview
from app.services.audit_service import record_audit_event
from app.services.notification_service import create_notification

router = APIRouter(prefix="/goals", tags=["Performance & Goals"])


class GoalCreateIn(BaseModel):
    employee_id: Optional[int] = None
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=4, max_length=2000)
    category: str = Field(default="Role Delivery")
    target_metric: Optional[str] = None
    due_date: Optional[date] = None
    training_module: Optional[str] = None


class GoalUpdateIn(BaseModel):
    progress_percent: Optional[int] = Field(default=None, ge=0, le=100)
    status: Optional[str] = None
    self_assessment: Optional[str] = None
    training_progress_percent: Optional[int] = Field(default=None, ge=0, le=100)


class FeedbackCreateIn(BaseModel):
    employee_id: int
    goal_id: Optional[int] = None
    feedback_type: str = Field(default="Coaching")
    comment: str = Field(min_length=3, max_length=2000)


class ReviewCreateIn(BaseModel):
    employee_id: int
    review_period: str = Field(min_length=2, max_length=40)
    quality_rating: Optional[int] = Field(default=None, ge=1, le=5)
    self_assessment: Optional[str] = None
    manager_summary: Optional[str] = None
    development_plan: Optional[str] = None
    status: str = Field(default="Draft")


@router.get("")
def list_goals(
    employee_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    emp: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(current_user)
    query = db.query(EmployeeGoal)

    if "goals:read_all" in perms:
        if employee_id is not None:
            query = query.filter(EmployeeGoal.employee_id == employee_id)
    elif "goals:read_team" in perms:
        report_ids = [e.id for e in db.query(Employee).filter(Employee.manager_id == emp.id).all()]
        allowed = set(report_ids + [emp.id])
        if employee_id is not None:
            if employee_id not in allowed:
                raise ForbiddenError("You can only view goals for yourself or your direct team.")
            query = query.filter(EmployeeGoal.employee_id == employee_id)
        else:
            query = query.filter(EmployeeGoal.employee_id.in_(allowed))
    else:
        if employee_id is not None and employee_id != emp.id:
            raise ForbiddenError("You can only view your own goals.")
        query = query.filter(EmployeeGoal.employee_id == emp.id)

    goals = query.order_by(EmployeeGoal.created_at.desc()).all()
    return [
        {
            "id": g.id,
            "employee_id": g.employee_id,
            "employee_name": g.employee.full_name if g.employee else None,
            "manager_name": g.manager.full_name if g.manager else None,
            "title": g.title,
            "description": g.description,
            "category": g.category,
            "target_metric": g.target_metric,
            "progress_percent": g.progress_percent,
            "due_date": g.due_date,
            "status": g.status,
            "self_assessment": g.self_assessment,
            "training_module": g.training_module,
            "training_progress_percent": g.training_progress_percent,
        }
        for g in goals
    ]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_goal(
    request: Request,
    payload: GoalCreateIn,
    current_user: User = Depends(require_permissions("goals:manage")),
    mgr: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    target_emp_id = payload.employee_id or mgr.id
    target_emp = db.query(Employee).filter(Employee.id == target_emp_id).first()
    if not target_emp:
        raise NotFoundError("Employee")

    with transactional_session(db):
        goal = EmployeeGoal(
            employee_id=target_emp.id,
            manager_employee_id=mgr.id,
            title=payload.title.strip(),
            description=payload.description.strip(),
            category=payload.category,
            target_metric=payload.target_metric,
            due_date=payload.due_date,
            training_module=payload.training_module,
        )
        db.add(goal)
        db.flush()
        create_notification(
            db,
            user_id=target_emp.user_id,
            event_type="assignment",
            title="New performance goal assigned",
            message=f"{mgr.full_name} added goal: '{goal.title}'.",
            entity_type="employee_goal",
            entity_id=goal.id,
        )
        record_audit_event(
            db,
            action="goal.created",
            entity_type="employee_goal",
            entity_id=goal.id,
            summary=f"Created goal '{goal.title}' for {target_emp.full_name}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )
    db.refresh(goal)
    return {"id": goal.id, "title": goal.title, "status": goal.status}


@router.patch("/{goal_id}")
def update_goal(
    goal_id: int,
    payload: GoalUpdateIn,
    current_user: User = Depends(get_current_user),
    emp: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    goal = db.query(EmployeeGoal).filter(EmployeeGoal.id == goal_id).first()
    if not goal:
        raise NotFoundError("Goal")
    perms = get_user_permissions(current_user)
    if goal.employee_id != emp.id and "goals:manage" not in perms:
        raise ForbiddenError("You are not authorized to update this goal.")

    updates = payload.model_dump(exclude_unset=True)
    with transactional_session(db):
        for k, v in updates.items():
            setattr(goal, k, v)
    db.refresh(goal)
    return {"id": goal.id, "progress_percent": goal.progress_percent, "status": goal.status}


@router.get("/feedback/all")
def list_feedback(
    current_user: User = Depends(get_current_user),
    emp: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(current_user)
    query = db.query(PerformanceFeedback)
    if "goals:read_all" not in perms:
        if "goals:read_team" in perms:
            report_ids = [e.id for e in db.query(Employee).filter(Employee.manager_id == emp.id).all()]
            query = query.filter(PerformanceFeedback.employee_id.in_(report_ids + [emp.id]))
        else:
            query = query.filter(PerformanceFeedback.employee_id == emp.id)

    items = query.order_by(PerformanceFeedback.created_at.desc()).all()
    return [
        {
            "id": f.id,
            "employee_id": f.employee_id,
            "employee_name": f.employee.full_name if f.employee else None,
            "author_name": f.author.full_name if f.author else None,
            "feedback_type": f.feedback_type,
            "comment": f.comment,
            "created_at": f.created_at,
        }
        for f in items
    ]


@router.post("/feedback", status_code=status.HTTP_201_CREATED)
def post_feedback(
    payload: FeedbackCreateIn,
    _current_user: User = Depends(require_permissions("goals:manage")),
    author: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    target = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not target:
        raise NotFoundError("Employee")

    with transactional_session(db):
        fb = PerformanceFeedback(
            employee_id=target.id,
            author_employee_id=author.id,
            goal_id=payload.goal_id,
            feedback_type=payload.feedback_type,
            comment=payload.comment.strip(),
        )
        db.add(fb)
        db.flush()
        create_notification(
            db,
            user_id=target.user_id,
            event_type="status_update",
            title=f"New {payload.feedback_type} feedback",
            message=f"{author.full_name} shared performance feedback.",
            entity_type="performance_feedback",
            entity_id=fb.id,
        )
    return {"id": fb.id, "message": "Feedback recorded."}


@router.get("/reviews/all")
def list_reviews(
    current_user: User = Depends(get_current_user),
    emp: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    perms = get_user_permissions(current_user)
    query = db.query(PerformanceReview)
    if "goals:read_all" not in perms:
        if "goals:read_team" in perms:
            report_ids = [e.id for e in db.query(Employee).filter(Employee.manager_id == emp.id).all()]
            query = query.filter(PerformanceReview.employee_id.in_(report_ids + [emp.id]))
        else:
            query = query.filter(PerformanceReview.employee_id == emp.id)

    reviews = query.order_by(PerformanceReview.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "employee_id": r.employee_id,
            "employee_name": r.employee.full_name if r.employee else None,
            "reviewer_name": r.reviewer.full_name if r.reviewer else None,
            "review_period": r.review_period,
            "quality_rating": r.quality_rating,
            "self_assessment": r.self_assessment,
            "manager_summary": r.manager_summary,
            "development_plan": r.development_plan,
            "status": r.status,
            "finalized_at": r.finalized_at,
        }
        for r in reviews
    ]


@router.post("/reviews", status_code=status.HTTP_201_CREATED)
def create_review(
    payload: ReviewCreateIn,
    _current_user: User = Depends(require_permissions("goals:manage")),
    reviewer: Employee = Depends(get_current_employee),
    db: Session = Depends(get_db),
):
    target = db.query(Employee).filter(Employee.id == payload.employee_id).first()
    if not target:
        raise NotFoundError("Employee")

    with transactional_session(db):
        rev = PerformanceReview(
            employee_id=target.id,
            reviewer_employee_id=reviewer.id,
            review_period=payload.review_period,
            quality_rating=payload.quality_rating,
            self_assessment=payload.self_assessment,
            manager_summary=payload.manager_summary,
            development_plan=payload.development_plan,
            status=payload.status,
            finalized_at=datetime.now(timezone.utc) if payload.status == "Finalized" else None,
        )
        db.add(rev)
        db.flush()
    return {"id": rev.id, "status": rev.status}
