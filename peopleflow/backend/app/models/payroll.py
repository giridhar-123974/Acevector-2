"""Read-only synthetic payroll support, queries, and employee document requests."""

from datetime import date, datetime
from typing import Any, Dict, Optional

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
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class PayrollRecord(Base, TimestampMixin):
    """Synthetic read-only payslip demonstration records."""

    __tablename__ = "payroll_records"
    __table_args__ = (
        UniqueConstraint("employee_id", "pay_period", name="uq_payroll_emp_period"),
        Index("ix_payroll_records_emp_period", "employee_id", "pay_period"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    pay_period: Mapped[str] = mapped_column(String(20), nullable=False)  # e.g. 2026-11
    pay_date: Mapped[date] = mapped_column(Date, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    basic_pay: Mapped[float] = mapped_column(Float, nullable=False)
    hra: Mapped[float] = mapped_column(Float, nullable=False)
    allowances: Mapped[float] = mapped_column(Float, nullable=False)
    gross_pay: Mapped[float] = mapped_column(Float, nullable=False)
    tax_deduction: Mapped[float] = mapped_column(Float, nullable=False)
    provident_fund: Mapped[float] = mapped_column(Float, nullable=False)
    other_deductions: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    net_pay: Mapped[float] = mapped_column(Float, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_system: Mapped[str] = mapped_column(String(60), default="Synthetic Demo Payroll", nullable=False)
    breakdown_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    employee = relationship("Employee", foreign_keys=[employee_id], lazy="selectin")


class PayrollCalendarEvent(Base, TimestampMixin):
    __tablename__ = "payroll_calendar_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    pay_period: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    cutoff_date: Mapped[date] = mapped_column(Date, nullable=False)
    salary_credit_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Scheduled", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class PayrollQuery(Base, TimestampMixin):
    __tablename__ = "payroll_queries"
    __table_args__ = (
        Index("ix_payroll_queries_emp_status", "employee_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    query_type: Mapped[str] = mapped_column(String(60), nullable=False)  # payslip_issue | deduction_query | reimbursement | tax_document
    pay_period: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    amount: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="Submitted", nullable=False)
    assigned_to_employee_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employees.id"), nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    linked_ticket_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("tickets.id"), nullable=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    employee = relationship("Employee", foreign_keys=[employee_id], lazy="selectin")
    assigned_to = relationship("Employee", foreign_keys=[assigned_to_employee_id], lazy="selectin")


class EmployeeDocumentRequest(Base, TimestampMixin):
    __tablename__ = "employee_document_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    request_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    document_type: Mapped[str] = mapped_column(String(60), nullable=False)  # experience_letter | relieving_letter | tax_statement | employment_verification
    purpose: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="Requested", nullable=False)  # Requested | Approved | Issued | Rejected
    reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    issued_document_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    linked_ticket_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("tickets.id"), nullable=True)
    issued_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    employee = relationship("Employee", foreign_keys=[employee_id], lazy="selectin")
