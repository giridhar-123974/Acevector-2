"""Employee onboarding workflow and checklist task models."""

from datetime import date, datetime
from typing import List, Optional

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class OnboardingRecord(Base, TimestampMixin):
    __tablename__ = "onboarding_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("employees.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    initiated_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    joining_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="In Progress", nullable=False)
    offer_reference: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    employee = relationship("Employee", foreign_keys=[employee_id], lazy="selectin")
    tasks: Mapped[List["OnboardingTask"]] = relationship(
        "OnboardingTask",
        back_populates="onboarding_record",
        cascade="all, delete-orphan",
        order_by="OnboardingTask.due_date",
        lazy="selectin",
    )


class OnboardingTask(Base, TimestampMixin):
    __tablename__ = "onboarding_tasks"
    __table_args__ = (
        Index("ix_onboarding_tasks_owner_status", "owner_department", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    onboarding_record_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("onboarding_records.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    phase: Mapped[str] = mapped_column(String(40), nullable=False)  # Pre-Onboarding | Day 1 | Day 2+
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    owner_department: Mapped[str] = mapped_column(String(60), nullable=False)  # HR | IT | Admin | Training | Manager
    assigned_to_employee_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employees.id"), nullable=True)
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Pending", nullable=False)  # Pending | In Progress | Completed | Blocked
    provisioning_requires_approval: Mapped[bool] = mapped_column(default=False, nullable=False)
    linked_ticket_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("tickets.id"), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completion_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    last_reminded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    onboarding_record: Mapped["OnboardingRecord"] = relationship("OnboardingRecord", back_populates="tasks")
    assigned_to = relationship("Employee", foreign_keys=[assigned_to_employee_id], lazy="selectin")
