"""Pydantic schemas for workflows, approvals, onboarding, leave, payroll, DSAR, notifications, integrations, and analytics."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field


# --- Workflows & Approvals ---

class WorkflowStepIn(BaseModel):
    step_order: int = Field(ge=1)
    step_name: str = Field(min_length=2, max_length=120)
    approver_type: str = Field(default="reporting_manager")
    approver_role_code: Optional[str] = None
    sla_hours: int = Field(default=24, ge=1, le=720)


class WorkflowCreate(BaseModel):
    code: str = Field(min_length=2, max_length=80)
    name: str = Field(min_length=2, max_length=150)
    request_category: str = Field(min_length=2, max_length=100)
    department_code: Optional[str] = None
    description: Optional[str] = None
    requires_approval: bool = True
    escalation_hours: int = Field(default=48, ge=1)
    reminder_hours: int = Field(default=24, ge=1)
    steps: List[WorkflowStepIn] = []


class WorkflowStepOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    step_order: int
    step_name: str
    approver_type: str
    approver_role_code: Optional[str] = None
    sla_hours: int
    allow_ai_auto_approve: bool


class WorkflowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    request_category: str
    department_code: Optional[str] = None
    description: Optional[str] = None
    requires_approval: bool
    escalation_hours: int
    reminder_hours: int
    is_active: bool
    steps: List[WorkflowStepOut] = []


class ApprovalDecisionIn(BaseModel):
    decision: str = Field(pattern="^(Approved|Rejected)$")
    comments: Optional[str] = Field(default=None, max_length=1000)
    rejection_reason: Optional[str] = Field(default=None, max_length=1000)


class ApprovalOut(BaseModel):
    id: int
    entity_type: str
    entity_id: int
    ticket_id: Optional[int] = None
    ticket_number: Optional[str] = None
    ticket_title: Optional[str] = None
    requester_employee_id: int
    requester_name: Optional[str] = None
    approver_employee_id: int
    approver_name: Optional[str] = None
    step_order: int
    status: str
    comments: Optional[str] = None
    rejection_reason: Optional[str] = None
    due_at: Optional[datetime] = None
    escalated_at: Optional[datetime] = None
    decided_at: Optional[datetime] = None
    created_at: datetime


# --- Onboarding ---

class OnboardingTaskUpdate(BaseModel):
    status: str = Field(pattern="^(Pending|In Progress|Completed|Blocked)$")
    completion_notes: Optional[str] = Field(default=None, max_length=1000)
    assigned_to_employee_id: Optional[int] = None


class OnboardingTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    onboarding_record_id: int
    phase: str
    title: str
    description: Optional[str] = None
    owner_department: str
    assigned_to_employee_id: Optional[int] = None
    assigned_to_name: Optional[str] = None
    due_date: date
    status: str
    provisioning_requires_approval: bool
    completed_at: Optional[datetime] = None
    completion_notes: Optional[str] = None


class OnboardingRecordOut(BaseModel):
    id: int
    employee_id: int
    employee_name: str
    employee_code: str
    department_name: Optional[str] = None
    designation: str
    joining_date: date
    status: str
    offer_reference: Optional[str] = None
    progress_percent: float
    total_tasks: int
    completed_tasks: int
    tasks: List[OnboardingTaskOut]


# --- Leave ---

class LeaveBalanceOut(BaseModel):
    id: int
    employee_id: int
    leave_type: str
    year: int
    allocated_days: float
    used_days: float
    pending_days: float
    available_days: float


class LeaveRequestCreate(BaseModel):
    leave_type: str = Field(pattern="^(Annual|Sick|Casual|Parental)$")
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=1000)


class LeaveDecisionIn(BaseModel):
    decision: str = Field(pattern="^(Approved|Rejected)$")
    comment: Optional[str] = Field(default=None, max_length=1000)


class LeaveRequestOut(BaseModel):
    id: int
    employee_id: int
    employee_name: Optional[str] = None
    leave_type: str
    start_date: date
    end_date: date
    total_days: float
    reason: str
    status: str
    approver_employee_id: Optional[int] = None
    approver_name: Optional[str] = None
    approval_comment: Optional[str] = None
    decided_at: Optional[datetime] = None
    created_at: datetime


class HolidayOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    holiday_date: date
    location: str
    is_optional: bool


# --- Payroll & Documents ---

class PayrollRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee_id: int
    pay_period: str
    pay_date: date
    currency: str
    basic_pay: float
    hra: float
    allowances: float
    gross_pay: float
    tax_deduction: float
    provident_fund: float
    other_deductions: float
    net_pay: float
    is_synthetic: bool
    source_system: str


class PayrollCalendarEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    pay_period: str
    cutoff_date: date
    salary_credit_date: date
    status: str
    notes: Optional[str] = None


class PayrollQueryCreate(BaseModel):
    query_type: str = Field(pattern="^(payslip_issue|deduction_query|reimbursement|tax_document)$")
    pay_period: Optional[str] = Field(default=None, max_length=20)
    subject: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=5, max_length=2000)
    amount: Optional[float] = Field(default=None, ge=0)


class PayrollQueryUpdate(BaseModel):
    status: str = Field(pattern="^(Submitted|Under Review|In Progress|Resolved|Closed)$")
    resolution_notes: Optional[str] = Field(default=None, max_length=2000)


class PayrollQueryOut(BaseModel):
    id: int
    query_number: str
    employee_id: int
    employee_name: Optional[str] = None
    query_type: str
    pay_period: Optional[str] = None
    subject: str
    description: str
    amount: Optional[float] = None
    status: str
    resolution_notes: Optional[str] = None
    created_at: datetime
    resolved_at: Optional[datetime] = None


class DocumentRequestCreate(BaseModel):
    document_type: str = Field(pattern="^(experience_letter|relieving_letter|tax_statement|employment_verification)$")
    purpose: Optional[str] = Field(default=None, max_length=500)


class DocumentRequestUpdate(BaseModel):
    status: str = Field(pattern="^(Requested|Approved|Issued|Rejected)$")
    issued_document_ref: Optional[str] = None


class DocumentRequestOut(BaseModel):
    id: int
    request_number: str
    employee_id: int
    employee_name: Optional[str] = None
    document_type: str
    purpose: Optional[str] = None
    status: str
    issued_document_ref: Optional[str] = None
    issued_at: Optional[datetime] = None
    created_at: datetime


# --- DSAR ---

class DataSourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str
    system_type: str
    owner_department: str
    owner_employee_id: Optional[int] = None
    contains_pii: bool
    description: Optional[str] = None


class DsarCreate(BaseModel):
    request_category: str = Field(pattern="^(access|export|rectification|erasure_review|restriction)$")
    subject_name: Optional[str] = None
    subject_email: Optional[EmailStr] = None
    jurisdiction: str = Field(default="Configurable Default", max_length=60)
    legal_deadline_days: Optional[int] = Field(default=None, ge=1, le=180)
    scope_details: str = Field(min_length=5, max_length=2000)


class DsarVerifyIdentityIn(BaseModel):
    verified: bool
    notes: Optional[str] = None


class DsarUpdateIn(BaseModel):
    status: Optional[str] = None
    data_owner_ids: Optional[List[int]] = None
    data_source_codes: Optional[List[str]] = None
    collected_summary: Optional[str] = None
    redaction_notes: Optional[str] = None
    mark_human_reviewed: Optional[bool] = None
    delivery_status: Optional[str] = None
    delivery_channel: Optional[str] = None


class DsarOut(BaseModel):
    id: int
    reference_number: str
    subject_employee_id: Optional[int] = None
    subject_name: str
    subject_email: str
    request_category: str
    jurisdiction: str
    legal_deadline_days: int
    due_at: datetime
    identity_verification_status: str
    identity_verified_at: Optional[datetime] = None
    status: str
    assigned_privacy_officer_id: Optional[int] = None
    data_owner_ids: List[int]
    data_source_codes: List[str]
    collected_summary: Optional[str] = None
    redaction_notes: Optional[str] = None
    human_reviewed_at: Optional[datetime] = None
    delivery_status: str
    delivery_channel: Optional[str] = None
    delivered_at: Optional[datetime] = None
    scope_details: str
    created_at: datetime


# --- Notifications & Integrations ---

class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    title: str
    message: str
    channel: str
    entity_type: Optional[str] = None
    entity_id: Optional[int] = None
    is_read: bool
    read_at: Optional[datetime] = None
    email_delivery_status: str
    created_at: datetime


class NotificationPrefUpdate(BaseModel):
    in_app_enabled: Optional[bool] = None
    email_enabled: Optional[bool] = None
    notify_on_assignment: Optional[bool] = None
    notify_on_approval: Optional[bool] = None
    notify_on_status_change: Optional[bool] = None
    notify_on_overdue: Optional[bool] = None
    notify_on_onboarding: Optional[bool] = None


class IntegrationExecuteIn(BaseModel):
    action: str = Field(min_length=2, max_length=100)
    payload: Dict[str, Any] = {}
    idempotency_key: Optional[str] = None
