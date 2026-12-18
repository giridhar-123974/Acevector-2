"""Intelligent work task management, progress tracking, blockers, and approvals models."""

from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, utcnow


class Task(Base, TimestampMixin):
    __tablename__ = "tasks"
    __table_args__ = (
        Index("ix_tasks_assignee_status", "assigned_to_employee_id", "status"),
        Index("ix_tasks_dept_status", "department_id", "status"),
        Index("ix_tasks_due_status", "due_date", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    instructions: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False)
    team_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("teams.id"), nullable=True)
    assigned_to_employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    assigned_by_manager_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    priority: Mapped[str] = mapped_column(String(30), default="Medium", nullable=False)  # Low | Medium | High | Critical
    status: Mapped[str] = mapped_column(
        String(40),
        default="Not Started",
        nullable=False,
    )  # Not Started | In Progress | Blocked | Submitted for Review | Changes Requested | Completed | Cancelled
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    estimated_hours: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    approval_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    related_project: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    blocker_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    subtasks_json: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    department = relationship("Department", foreign_keys=[department_id], lazy="selectin")
    team = relationship("Team", foreign_keys=[team_id], lazy="selectin")
    assigned_to = relationship("Employee", foreign_keys=[assigned_to_employee_id], lazy="selectin")
    assigned_by = relationship("Employee", foreign_keys=[assigned_by_manager_id], lazy="selectin")
    updates: Mapped[List["TaskUpdate"]] = relationship(
        "TaskUpdate",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskUpdate.created_at.desc()",
    )
    comments: Mapped[List["TaskComment"]] = relationship(
        "TaskComment",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskComment.created_at.asc()",
    )
    attachments: Mapped[List["TaskAttachment"]] = relationship(
        "TaskAttachment",
        back_populates="task",
        cascade="all, delete-orphan",
    )
    approvals: Mapped[List["TaskApproval"]] = relationship(
        "TaskApproval",
        back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskApproval.created_at.desc()",
    )


class TaskUpdate(Base):
    __tablename__ = "task_updates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    updated_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    previous_status: Mapped[str] = mapped_column(String(40), nullable=False)
    new_status: Mapped[str] = mapped_column(String(40), nullable=False)
    progress_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    blocker_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    task: Mapped["Task"] = relationship("Task", back_populates="updates")
    updated_by = relationship("User", lazy="selectin")


class TaskComment(Base, TimestampMixin):
    __tablename__ = "task_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    author_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)

    task: Mapped["Task"] = relationship("Task", back_populates="comments")
    author = relationship("User", lazy="selectin")


class TaskAttachment(Base, TimestampMixin):
    __tablename__ = "task_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)

    task: Mapped["Task"] = relationship("Task", back_populates="attachments")


class TaskApproval(Base, TimestampMixin):
    __tablename__ = "task_approvals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), nullable=False, index=True)
    requester_employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    reviewer_employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    decision: Mapped[str] = mapped_column(String(40), nullable=False)  # Approved | Rejected | Changes Requested
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    task: Mapped["Task"] = relationship("Task", back_populates="approvals")
    requester = relationship("Employee", foreign_keys=[requester_employee_id], lazy="selectin")
    reviewer = relationship("Employee", foreign_keys=[reviewer_employee_id], lazy="selectin")
