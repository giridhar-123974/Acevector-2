"""Configurable approval workflow engine models."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Workflow(Base, TimestampMixin):
    __tablename__ = "workflows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(80), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    request_category: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    department_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    escalation_hours: Mapped[int] = mapped_column(Integer, default=48, nullable=False)
    reminder_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rules_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    steps: Mapped[List["WorkflowStep"]] = relationship(
        "WorkflowStep",
        back_populates="workflow",
        cascade="all, delete-orphan",
        order_by="WorkflowStep.step_order",
        lazy="selectin",
    )


class WorkflowStep(Base, TimestampMixin):
    __tablename__ = "workflow_steps"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(Integer, ForeignKey("workflows.id", ondelete="CASCADE"), nullable=False, index=True)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    step_name: Mapped[str] = mapped_column(String(120), nullable=False)
    approver_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
    )  # reporting_manager | role | specific_employee
    approver_role_code: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    sla_hours: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    allow_ai_auto_approve: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    workflow: Mapped["Workflow"] = relationship("Workflow", back_populates="steps")


class Approval(Base, TimestampMixin):
    __tablename__ = "approvals"
    __table_args__ = (
        Index("ix_approvals_approver_status", "approver_employee_id", "status"),
        Index("ix_approvals_entity", "entity_type", "entity_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("workflows.id"), nullable=True)
    workflow_step_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("workflow_steps.id"), nullable=True)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)  # ticket | leave_request | dsar_request
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    ticket_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=True, index=True)
    requester_employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    approver_employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Pending", nullable=False)  # Pending | Approved | Rejected | Escalated
    comments: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejection_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    reminded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    escalated_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    requester = relationship("Employee", foreign_keys=[requester_employee_id], lazy="selectin")
    approver = relationship("Employee", foreign_keys=[approver_employee_id], lazy="selectin")
    ticket = relationship("Ticket", foreign_keys=[ticket_id], lazy="selectin")
