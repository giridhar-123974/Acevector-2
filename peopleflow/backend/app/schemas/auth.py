"""Pydantic schemas for authentication, users, employees, roles, and departments."""

from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    department_id: Optional[int] = None
    designation: str = Field(default="Associate", min_length=2, max_length=120)
    location: str = Field(default="Bengaluru HQ", min_length=2, max_length=100)


class RoleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: Optional[str] = None


class DepartmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    description: Optional[str] = None
    head_employee_id: Optional[int] = None
    sla_hours: int
    is_active: bool


class DepartmentCreate(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=120)
    description: Optional[str] = None
    sla_hours: int = Field(default=24, ge=1, le=720)


class DepartmentUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    head_employee_id: Optional[int] = None
    sla_hours: Optional[int] = Field(default=None, ge=1, le=720)
    is_active: Optional[bool] = None


class TeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    department_id: int
    leader_employee_id: Optional[int] = None
    description: Optional[str] = None
    is_active: bool


class TeamCreate(BaseModel):
    code: str = Field(min_length=2, max_length=50)
    name: str = Field(min_length=2, max_length=120)
    department_id: int
    leader_employee_id: Optional[int] = None
    description: Optional[str] = None


class EmployeeSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_code: str
    full_name: str
    email: EmailStr
    department_id: int
    department_name: Optional[str] = None
    team_id: Optional[int] = None
    team_name: Optional[str] = None
    designation: str
    manager_id: Optional[int] = None
    joining_date: date
    employment_status: str
    location: str
    skills: List[str] = []


class EmployeeDetailOut(EmployeeSummaryOut):
    user_id: int
    role_code: Optional[str] = None
    role_name: Optional[str] = None
    manager_name: Optional[str] = None
    phone: Optional[str] = None
    bank_account_last4: Optional[str] = None
    tax_identifier_masked: Optional[str] = None


class EmployeeCreate(BaseModel):
    employee_code: Optional[str] = Field(default=None, max_length=40)
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(default="Password123!", min_length=8, max_length=128)
    role_code: str = Field(default="employee")
    department_id: int
    team_id: Optional[int] = None
    designation: str = Field(min_length=2, max_length=120)
    manager_id: Optional[int] = None
    joining_date: date
    employment_status: str = Field(default="active")
    location: str = Field(default="Bengaluru HQ")
    phone: Optional[str] = None
    skills: List[str] = []
    offer_reference: Optional[str] = None
    trigger_onboarding: bool = True


class EmployeeUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    department_id: Optional[int] = None
    team_id: Optional[int] = None
    designation: Optional[str] = Field(default=None, min_length=2, max_length=120)
    manager_id: Optional[int] = None
    employment_status: Optional[str] = None
    location: Optional[str] = None
    phone: Optional[str] = None
    skills: Optional[List[str]] = None
    role_code: Optional[str] = None
    bank_account_last4: Optional[str] = Field(default=None, max_length=8)


class UserProfileOut(BaseModel):
    id: int
    email: EmailStr
    full_name: str
    role: RoleOut
    permissions: List[str]
    employee: Optional[EmployeeDetailOut] = None
    last_login_at: Optional[datetime] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    user: UserProfileOut
