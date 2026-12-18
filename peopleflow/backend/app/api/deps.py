"""FastAPI authentication and server-side RBAC dependencies."""

from typing import Callable, Iterable, Set

import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.permissions import ROLE_PERMISSIONS
from app.core.security import decode_token
from app.models.auth import Employee, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and verify the authenticated user from a Bearer JWT token."""
    if not credentials or not credentials.credentials:
        raise UnauthorizedError("Missing authentication token.")
    try:
        payload = decode_token(credentials.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Authentication token has expired.") from exc
    except jwt.InvalidTokenError as exc:
        raise UnauthorizedError("Invalid authentication token.") from exc

    user_id = payload.get("sub")
    if not user_id:
        raise UnauthorizedError("Invalid token subject.")

    user = db.query(User).filter(User.id == int(user_id)).first()
    if not user or not user.is_active:
        raise UnauthorizedError("Account is inactive or not found.")
    return user


def get_current_employee(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Employee:
    """Return the employee profile linked to the authenticated user."""
    emp = db.query(Employee).filter(Employee.user_id == current_user.id).first()
    if not emp:
        raise ForbiddenError("No employee profile is linked to this account.")
    return emp


def get_user_permissions(user: User) -> Set[str]:
    """Compute effective permission codes from DB role permissions and canonical policy matrix."""
    perms: Set[str] = set()
    if user.role:
        perms.update(ROLE_PERMISSIONS.get(user.role.code, frozenset()))
        for perm in user.role.permissions:
            perms.add(perm.code)
    return perms


def require_permissions(*required: str) -> Callable[[User], User]:
    """Dependency enforcing that the authenticated user holds all listed permissions."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        user_perms = get_user_permissions(current_user)
        missing = [p for p in required if p not in user_perms]
        if missing:
            raise ForbiddenError(f"Missing required permission(s): {', '.join(missing)}")
        return current_user

    return _checker


def require_any_permission(*options: str) -> Callable[[User], User]:
    """Dependency enforcing that the authenticated user holds at least one listed permission."""

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        user_perms = get_user_permissions(current_user)
        if not any(p in user_perms for p in options):
            raise ForbiddenError("You are not authorized to access this resource.")
        return current_user

    return _checker


def require_roles(*allowed_roles: Iterable[str]) -> Callable[[User], User]:
    """Dependency enforcing that the user has one of the specified role codes."""
    flat_roles = {str(r) for r in allowed_roles}

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if not current_user.role or current_user.role.code not in flat_roles:
            raise ForbiddenError("Your role does not allow this operation.")
        return current_user

    return _checker


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"
