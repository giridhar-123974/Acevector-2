"""Pydantic schemas for Intelligent Task Management."""

from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


ALLOWED_TASK_PRIORITIES = {"Low", "Medium", "High", "Critical"}
ALLOWED_TASK_STATUSES = {
    "Not Started",
    "In Progress",
    "Blocked",
    "Submitted for Review",
    "Changes Requested",
    "Completed",
    "Cancelled",
}


class SubtaskItem(BaseModel):
    id: str
    title: str
    done: bool = False


class TaskCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(min_length=4, max_length=4000)
    instructions: Optional[str] = Field(default=None, max_length=4000)
    department_id: int
    team_id: Optional[int] = None
    assigned_to_employee_id: int
    priority: str = Field(default="Medium")
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    estimated_hours: Optional[float] = Field(default=None, ge=0.5, le=1000)
    approval_required: bool = True
    related_project: Optional[str] = Field(default=None, max_length=120)
    subtasks: List[SubtaskItem] = []


class TaskEdit(BaseModel):
    title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    description: Optional[str] = None
    instructions: Optional[str] = None
    department_id: Optional[int] = None
    team_id: Optional[int] = None
    assigned_to_employee_id: Optional[int] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    estimated_hours: Optional[float] = Field(default=None, ge=0.5, le=1000)
    approval_required: Optional[bool] = None
    related_project: Optional[str] = None
    subtasks: Optional[List[SubtaskItem]] = None


class TaskProgressUpdateIn(BaseModel):
    status: Optional[str] = None
    progress_percent: int = Field(ge=0, le=100)
    notes: Optional[str] = Field(default=None, max_length=2000)
    blocker_reason: Optional[str] = Field(default=None, max_length=1000)
    subtasks: Optional[List[SubtaskItem]] = None


class TaskSubmitIn(BaseModel):
    notes: Optional[str] = Field(default=None, max_length=2000)


class TaskDecisionIn(BaseModel):
    comments: Optional[str] = Field(default=None, max_length=2000)
    request_changes: bool = False


class TaskCommentIn(BaseModel):
    body: str = Field(min_length=1, max_length=3000)


class TaskUpdateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    updated_by_user_id: int
    updated_by_name: Optional[str] = None
    previous_status: str
    new_status: str
    progress_percent: int
    notes: Optional[str] = None
    blocker_reason: Optional[str] = None
    created_at: datetime


class TaskCommentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    author_user_id: int
    author_name: Optional[str] = None
    body: str
    created_at: datetime


class TaskAttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    file_name: str
    content_type: str
    file_size_bytes: int
    created_at: datetime


class TaskApprovalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    task_id: int
    requester_employee_id: int
    requester_name: Optional[str] = None
    reviewer_employee_id: int
    reviewer_name: Optional[str] = None
    decision: str
    comments: Optional[str] = None
    decided_at: datetime


class TaskOut(BaseModel):
    id: int
    task_number: str
    title: str
    description: str
    instructions: Optional[str] = None
    department_id: int
    department_name: Optional[str] = None
    team_id: Optional[int] = None
    team_name: Optional[str] = None
    assigned_to_employee_id: int
    assigned_to_name: Optional[str] = None
    assigned_by_manager_id: int
    assigned_by_name: Optional[str] = None
    priority: str
    status: str
    progress_percent: int
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    estimated_hours: Optional[float] = None
    approval_required: bool
    related_project: Optional[str] = None
    blocker_reason: Optional[str] = None
    subtasks: List[SubtaskItem] = []
    submitted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    updates: List[TaskUpdateOut] = []
    comments: List[TaskCommentOut] = []
    attachments: List[TaskAttachmentOut] = []
    approvals: List[TaskApprovalOut] = []
