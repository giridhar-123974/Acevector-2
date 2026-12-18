"""Smart employee requests and ticket management models."""

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean,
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

from app.models.base import Base, TimestampMixin


class EmployeeRequest(Base, TimestampMixin):
    __tablename__ = "employee_requests"
    __table_args__ = (
        Index("ix_employee_requests_emp_status", "employee_id", "status"),
        Index("ix_employee_requests_dept_status", "department_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    raw_message: Mapped[str] = mapped_column(Text, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    priority: Mapped[str] = mapped_column(String(30), default="Normal", nullable=False)
    requires_approval: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Submitted", nullable=False)

    # AI classification metadata & override tracking
    ai_classified_department: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    ai_classified_category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    ai_confidence: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    ai_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_provider_used: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    classification_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    was_manually_corrected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    manual_correction_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_auto_eligible: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    employee = relationship("Employee", foreign_keys=[employee_id], lazy="selectin")
    department = relationship("Department", foreign_keys=[department_id], lazy="selectin")
    ticket: Mapped[Optional["Ticket"]] = relationship(
        "Ticket",
        back_populates="employee_request",
        uselist=False,
        cascade="all, delete-orphan",
    )


class Ticket(Base, TimestampMixin):
    __tablename__ = "tickets"
    __table_args__ = (
        Index("ix_tickets_dept_status", "department_id", "status"),
        Index("ix_tickets_assignee_status", "assigned_to_employee_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    request_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("employee_requests.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False, index=True)
    department_id: Mapped[int] = mapped_column(Integer, ForeignKey("departments.id"), nullable=False)
    assigned_to_employee_id: Mapped[Optional[int]] = mapped_column(
        Integer,
        ForeignKey("employees.id"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    priority: Mapped[str] = mapped_column(String(30), default="Normal", nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="Submitted", nullable=False)
    due_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    employee_request: Mapped["EmployeeRequest"] = relationship("EmployeeRequest", back_populates="ticket", lazy="selectin")
    employee = relationship("Employee", foreign_keys=[employee_id], lazy="selectin")
    assigned_to = relationship("Employee", foreign_keys=[assigned_to_employee_id], lazy="selectin")
    department = relationship("Department", foreign_keys=[department_id], lazy="selectin")
    comments: Mapped[List["TicketComment"]] = relationship(
        "TicketComment",
        back_populates="ticket",
        cascade="all, delete-orphan",
        order_by="TicketComment.created_at",
    )
    attachments: Mapped[List["TicketAttachment"]] = relationship(
        "TicketAttachment",
        back_populates="ticket",
        cascade="all, delete-orphan",
    )


class TicketComment(Base, TimestampMixin):
    __tablename__ = "ticket_comments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(Integer, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    author_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    ticket: Mapped["Ticket"] = relationship("Ticket", back_populates="comments")
    author = relationship("User", lazy="selectin")


class TicketAttachment(Base, TimestampMixin):
    __tablename__ = "ticket_attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(Integer, ForeignKey("tickets.id", ondelete="CASCADE"), nullable=False, index=True)
    uploaded_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)

    ticket: Mapped["Ticket"] = relationship("Ticket", back_populates="attachments")
