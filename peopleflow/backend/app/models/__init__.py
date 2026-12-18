"""Exports all SQLAlchemy ORM models for Alembic metadata discovery."""

from app.models.base import Base
from app.models.auth import Department, Employee, Permission, Role, Team, User, role_permissions
from app.models.tasks import Task, TaskApproval, TaskAttachment, TaskComment, TaskUpdate
from app.models.performance import EmployeeGoal, PerformanceFeedback, PerformanceReview
from app.models.requests import EmployeeRequest, Ticket, TicketAttachment, TicketComment
from app.models.workflows import Approval, Workflow, WorkflowStep
from app.models.knowledge import DocumentEmbedding, Policy, PolicyVersion
from app.models.onboarding import OnboardingRecord, OnboardingTask
from app.models.leave import HolidayCalendar, LeaveBalance, LeaveRequest
from app.models.payroll import (
    EmployeeDocumentRequest,
    PayrollCalendarEvent,
    PayrollQuery,
    PayrollRecord,
)
from app.models.dsar import DataSource, DsarRequest
from app.models.operations import (
    AuditLog,
    Integration,
    IntegrationLog,
    Notification,
    NotificationPreference,
)

__all__ = [
    "Base",
    "Role",
    "Permission",
    "role_permissions",
    "Department",
    "Team",
    "User",
    "Employee",
    "Task",
    "TaskUpdate",
    "TaskComment",
    "TaskAttachment",
    "TaskApproval",
    "EmployeeGoal",
    "PerformanceReview",
    "PerformanceFeedback",
    "EmployeeRequest",
    "Ticket",
    "TicketComment",
    "TicketAttachment",
    "Workflow",
    "WorkflowStep",
    "Approval",
    "Policy",
    "PolicyVersion",
    "DocumentEmbedding",
    "OnboardingRecord",
    "OnboardingTask",
    "LeaveBalance",
    "LeaveRequest",
    "HolidayCalendar",
    "PayrollRecord",
    "PayrollCalendarEvent",
    "PayrollQuery",
    "EmployeeDocumentRequest",
    "DataSource",
    "DsarRequest",
    "Notification",
    "NotificationPreference",
    "Integration",
    "IntegrationLog",
    "AuditLog",
]
