"""Employee profile serialization and authorization helpers."""

from typing import Set

from app.models.auth import Employee, User
from app.schemas.auth import EmployeeDetailOut, EmployeeSummaryOut


def serialize_employee_summary(emp: Employee) -> EmployeeSummaryOut:
    return EmployeeSummaryOut(
        id=emp.id,
        employee_code=emp.employee_code,
        full_name=emp.full_name,
        email=emp.email,
        department_id=emp.department_id,
        department_name=emp.department.name if emp.department else None,
        team_id=emp.team_id,
        team_name=emp.team.name if emp.team else None,
        designation=emp.designation,
        manager_id=emp.manager_id,
        joining_date=emp.joining_date,
        employment_status=emp.employment_status,
        location=emp.location,
        skills=emp.skills or [],
    )


def serialize_employee_detail(
    emp: Employee,
    viewer: User,
    viewer_permissions: Set[str],
) -> EmployeeDetailOut:
    """Include confidential HR/payroll identifiers only for owner or authorized HR/Admin roles."""
    is_owner = viewer.id == emp.user_id
    can_view_sensitive = is_owner or ("employees:read_sensitive" in viewer_permissions)
    return EmployeeDetailOut(
        id=emp.id,
        user_id=emp.user_id,
        employee_code=emp.employee_code,
        full_name=emp.full_name,
        email=emp.email,
        department_id=emp.department_id,
        department_name=emp.department.name if emp.department else None,
        team_id=emp.team_id,
        team_name=emp.team.name if emp.team else None,
        designation=emp.designation,
        manager_id=emp.manager_id,
        manager_name=emp.manager.full_name if emp.manager else None,
        joining_date=emp.joining_date,
        employment_status=emp.employment_status,
        location=emp.location,
        skills=emp.skills or [],
        role_code=emp.user.role.code if emp.user and emp.user.role else None,
        role_name=emp.user.role.name if emp.user and emp.user.role else None,
        phone=emp.phone if can_view_sensitive else None,
        bank_account_last4=emp.bank_account_last4 if can_view_sensitive else None,
        tax_identifier_masked=emp.tax_identifier_masked if can_view_sensitive else None,
    )
