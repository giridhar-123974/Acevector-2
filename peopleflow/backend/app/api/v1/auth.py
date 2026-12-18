"""Authentication and current-user endpoints."""

from datetime import date, datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_client_ip, get_current_user, get_user_permissions, require_permissions
from app.core.config import settings
from app.core.database import get_db, transactional_session
from app.core.exceptions import ConflictError, NotFoundError, UnauthorizedError
from app.core.rate_limit import limiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models.auth import Department, Employee, Role, User
from app.models.leave import LeaveBalance
from app.schemas.auth import DepartmentOut, LoginRequest, RegisterRequest, RoleOut, TokenResponse, UserProfileOut
from app.services.audit_service import record_audit_event
from app.services.employee_service import serialize_employee_detail
from app.services.notification_service import create_notification

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _build_user_profile(user: User) -> UserProfileOut:
    perms = sorted(get_user_permissions(user))
    emp_out = (
        serialize_employee_detail(user.employee, user, set(perms))
        if user.employee
        else None
    )
    return UserProfileOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=RoleOut.model_validate(user.role),
        permissions=perms,
        employee=emp_out,
        last_login_at=user.last_login_at,
    )


@router.get("/public-departments", response_model=List[DepartmentOut])
def list_public_departments(db: Session = Depends(get_db)):
    """Public department list for the account creation form."""
    depts = db.query(Department).filter(Department.is_active.is_(True)).order_by(Department.name.asc()).all()
    return [DepartmentOut.model_validate(d) for d in depts]


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/minute")
def register_account(request: Request, payload: RegisterRequest, db: Session = Depends(get_db)):
    """Self-service employee account registration (always assigns standard employee role)."""
    email_lower = payload.email.lower().strip()
    if db.query(User).filter(User.email == email_lower).first():
        raise ConflictError("An account with this email already exists. Please sign in instead.")

    employee_role = db.query(Role).filter(Role.code == "employee").first()
    if not employee_role:
        raise NotFoundError("Default employee role")

    dept = None
    if payload.department_id is not None:
        dept = db.query(Department).filter(Department.id == payload.department_id, Department.is_active.is_(True)).first()
        if not dept:
            raise NotFoundError("Department")
    if not dept:
        dept = db.query(Department).filter(Department.is_active.is_(True)).order_by(Department.id.asc()).first()
    if not dept:
        raise NotFoundError("Department")

    # Assign reporting manager from department head if available
    manager_id = dept.head_employee_id
    now = datetime.now(timezone.utc)
    today = date.today()

    with transactional_session(db):
        user = User(
            email=email_lower,
            password_hash=hash_password(payload.password),
            full_name=payload.full_name.strip(),
            role_id=employee_role.id,
            is_active=True,
            last_login_at=now,
        )
        db.add(user)
        db.flush()

        emp_code = f"PF-{2000 + user.id}"
        emp = Employee(
            user_id=user.id,
            employee_code=emp_code,
            full_name=payload.full_name.strip(),
            email=email_lower,
            department_id=dept.id,
            designation=payload.designation.strip(),
            manager_id=manager_id,
            joining_date=today,
            employment_status="active",
            location=payload.location.strip(),
            skills=[],
        )
        db.add(emp)
        db.flush()

        for ltype, days in [("Annual", 18.0), ("Sick", 10.0), ("Casual", 6.0)]:
            db.add(
                LeaveBalance(
                    employee_id=emp.id,
                    leave_type=ltype,
                    year=today.year,
                    allocated_days=days,
                    used_days=0.0,
                    pending_days=0.0,
                )
            )

        create_notification(
            db,
            user_id=user.id,
            event_type="onboarding",
            title="Welcome to PeopleFlow AI",
            message=(
                f"Your employee workspace ({emp_code}) in {dept.name} is ready. "
                "Explore assigned tasks, raise AI requests, or ask policy questions anytime."
            ),
            entity_type="employee",
            entity_id=emp.id,
        )
        record_audit_event(
            db,
            action="auth.register",
            entity_type="user",
            entity_id=user.id,
            summary=f"Self-registered employee account {email_lower} ({emp_code})",
            actor=user,
            details={"department": dept.name},
            ip_address=get_client_ip(request),
        )

    db.refresh(user)
    token = create_access_token(subject=str(user.id), role=user.role.code)
    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=_build_user_profile(user),
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("20/minute")
def login(request: Request, payload: LoginRequest, db: Session = Depends(get_db)):
    """Authenticate with email and password and receive a signed JWT."""
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        record_audit_event(
            db,
            action="auth.login_failed",
            entity_type="user",
            entity_id=payload.email.lower(),
            summary=f"Failed login attempt for {payload.email.lower()}",
            ip_address=get_client_ip(request),
        )
        db.commit()
        raise UnauthorizedError("Invalid email or password.")

    if not user.is_active:
        raise UnauthorizedError("This account has been deactivated.")

    user.last_login_at = datetime.now(timezone.utc)
    token = create_access_token(subject=str(user.id), role=user.role.code)
    record_audit_event(
        db,
        action="auth.login",
        entity_type="user",
        entity_id=user.id,
        summary=f"User {user.email} logged in",
        actor=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=token,
        expires_in_minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES,
        user=_build_user_profile(user),
    )


@router.post("/logout")
def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record user logout event for audit trail (stateless JWT client discards token)."""
    record_audit_event(
        db,
        action="auth.logout",
        entity_type="user",
        entity_id=current_user.id,
        summary=f"User {current_user.email} logged out",
        actor=current_user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {"message": "Logged out successfully."}


@router.get("/me", response_model=UserProfileOut)
def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile, role, and effective permissions."""
    return _build_user_profile(current_user)


@router.get("/roles", response_model=List[RoleOut])
def list_roles(
    _current_user: User = Depends(require_permissions("employees:read_directory")),
    db: Session = Depends(get_db),
):
    """List available RBAC roles."""
    roles = db.query(Role).order_by(Role.id.asc()).all()
    return [RoleOut.model_validate(r) for r in roles]
