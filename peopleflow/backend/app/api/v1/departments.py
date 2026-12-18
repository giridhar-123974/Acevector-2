"""Department configuration endpoints."""

from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, require_permissions
from app.core.database import get_db, transactional_session
from app.core.exceptions import ConflictError, NotFoundError
from app.models.auth import Department, Team, User
from app.schemas.auth import (
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    TeamCreate,
    TeamOut,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/departments", tags=["Departments"])


@router.get("", response_model=List[DepartmentOut])
def list_departments(
    _current_user: User = Depends(require_permissions("departments:read")),
    db: Session = Depends(get_db),
):
    depts = db.query(Department).order_by(Department.id.asc()).all()
    return [DepartmentOut.model_validate(d) for d in depts]


@router.post("", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    request: Request,
    payload: DepartmentCreate,
    current_user: User = Depends(require_permissions("departments:manage")),
    db: Session = Depends(get_db),
):
    code_upper = payload.code.upper()
    if db.query(Department).filter((Department.code == code_upper) | (Department.name == payload.name)).first():
        raise ConflictError("Department code or name already exists.")

    with transactional_session(db):
        dept = Department(
            code=code_upper,
            name=payload.name,
            description=payload.description,
            sla_hours=payload.sla_hours,
        )
        db.add(dept)
        db.flush()
        record_audit_event(
            db,
            action="department.created",
            entity_type="department",
            entity_id=dept.id,
            summary=f"Created department {dept.name} ({dept.code})",
            actor=current_user,
            ip_address=get_client_ip(request),
        )

    db.refresh(dept)
    return DepartmentOut.model_validate(dept)


@router.get("/teams/all", response_model=List[TeamOut])
def list_teams(
    _current_user: User = Depends(require_permissions("departments:read")),
    db: Session = Depends(get_db),
):
    teams = db.query(Team).order_by(Team.id.asc()).all()
    return [TeamOut.model_validate(t) for t in teams]


@router.post("/teams", response_model=TeamOut, status_code=status.HTTP_201_CREATED)
def create_team(
    request: Request,
    payload: TeamCreate,
    current_user: User = Depends(require_permissions("departments:manage")),
    db: Session = Depends(get_db),
):
    code_upper = payload.code.upper().strip()
    if db.query(Team).filter(Team.code == code_upper).first():
        raise ConflictError("Team code already exists.")
    dept = db.query(Department).filter(Department.id == payload.department_id).first()
    if not dept:
        raise NotFoundError("Department")

    with transactional_session(db):
        team = Team(
            code=code_upper,
            name=payload.name,
            department_id=dept.id,
            leader_employee_id=payload.leader_employee_id,
            description=payload.description,
        )
        db.add(team)
        db.flush()
        record_audit_event(
            db,
            action="team.created",
            entity_type="team",
            entity_id=team.id,
            summary=f"Created team {team.name} in {dept.name}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )
    db.refresh(team)
    return TeamOut.model_validate(team)


@router.patch("/{department_id}", response_model=DepartmentOut)
def update_department(
    request: Request,
    department_id: int,
    payload: DepartmentUpdate,
    current_user: User = Depends(require_permissions("departments:manage")),
    db: Session = Depends(get_db),
):
    dept = db.query(Department).filter(Department.id == department_id).first()
    if not dept:
        raise NotFoundError("Department")

    updates = payload.model_dump(exclude_unset=True)
    with transactional_session(db):
        for field, value in updates.items():
            setattr(dept, field, value)
        record_audit_event(
            db,
            action="department.updated",
            entity_type="department",
            entity_id=dept.id,
            summary=f"Updated department {dept.name}",
            actor=current_user,
            details=updates,
            ip_address=get_client_ip(request),
        )

    db.refresh(dept)
    return DepartmentOut.model_validate(dept)


@router.get("/teams/all", response_model=List[TeamOut])
def list_teams(
    _current_user: User = Depends(require_permissions("departments:read")),
    db: Session = Depends(get_db),
):
    teams = db.query(Team).order_by(Team.id.asc()).all()
    return [TeamOut.model_validate(t) for t in teams]


@router.post("/teams", response_model=TeamOut, status_code=status.HTTP_201_CREATED)
def create_team(
    request: Request,
    payload: TeamCreate,
    current_user: User = Depends(require_permissions("departments:manage")),
    db: Session = Depends(get_db),
):
    code_upper = payload.code.upper().strip()
    if db.query(Team).filter(Team.code == code_upper).first():
        raise ConflictError("Team code already exists.")
    dept = db.query(Department).filter(Department.id == payload.department_id).first()
    if not dept:
        raise NotFoundError("Department")

    with transactional_session(db):
        team = Team(
            code=code_upper,
            name=payload.name,
            department_id=dept.id,
            leader_employee_id=payload.leader_employee_id,
            description=payload.description,
        )
        db.add(team)
        db.flush()
        record_audit_event(
            db,
            action="team.created",
            entity_type="team",
            entity_id=team.id,
            summary=f"Created team {team.name} in {dept.name}",
            actor=current_user,
            ip_address=get_client_ip(request),
        )
    db.refresh(team)
    return TeamOut.model_validate(team)
