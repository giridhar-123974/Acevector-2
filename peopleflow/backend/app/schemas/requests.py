"""Pydantic schemas for smart requests, AI classification, and ticket management."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


ALLOWED_TICKET_STATUSES = [
    "Submitted",
    "Under Review",
    "Pending Approval",
    "Approved",
    "Rejected",
    "Assigned",
    "In Progress",
    "Waiting for Employee",
    "Resolved",
    "Closed",
]


class SmartRequestCreate(BaseModel):
    message: str = Field(min_length=4, max_length=4000)
    title: Optional[str] = Field(default=None, max_length=200)
    priority_override: Optional[str] = Field(default=None)
    department_override: Optional[str] = Field(default=None)


class ClassificationPreviewRequest(BaseModel):
    message: str = Field(min_length=2, max_length=4000)


class ClassificationOut(BaseModel):
    department: str
    category: str
    priority: str
    requires_approval: bool
    reason: str
    confidence: float
    provider_used: str


class RequestReclassify(BaseModel):
    department: str
    category: Optional[str] = None
    priority: Optional[str] = None
    requires_approval: Optional[bool] = None
    reason: str = Field(min_length=3, max_length=500)


class TicketCommentCreate(BaseModel):
    body: str = Field(min_length=1, max_length=3000)
    is_internal: bool = False


class TicketCommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    author_user_id: int
    author_name: Optional[str] = None
    body: str
    is_internal: bool
    created_at: datetime


class TicketAttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    file_name: str
    content_type: str
    file_size_bytes: int
    created_at: datetime


class TicketUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_to_employee_id: Optional[int] = None
    resolution_notes: Optional[str] = None


class TicketOut(BaseModel):
    id: int
    ticket_number: str
    request_id: int
    employee_id: int
    employee_name: Optional[str] = None
    employee_code: Optional[str] = None
    department_id: int
    department_name: Optional[str] = None
    assigned_to_employee_id: Optional[int] = None
    assigned_to_name: Optional[str] = None
    title: str
    description: str
    category: str
    priority: str
    status: str
    due_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    closed_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    comments: List[TicketCommentOut] = []
    attachments: List[TicketAttachmentOut] = []


class EmployeeRequestOut(BaseModel):
    id: int
    request_number: str
    employee_id: int
    employee_name: Optional[str] = None
    raw_message: str
    title: str
    department_id: int
    department_name: Optional[str] = None
    category: str
    priority: str
    requires_approval: bool
    status: str
    ai_classified_department: Optional[str] = None
    ai_classified_category: Optional[str] = None
    ai_confidence: Optional[float] = None
    ai_reason: Optional[str] = None
    ai_provider_used: Optional[str] = None
    classification_json: Optional[Dict[str, Any]] = None
    was_manually_corrected: bool
    manual_correction_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    ticket: Optional[TicketOut] = None
