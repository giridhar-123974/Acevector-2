"""Employee goals, performance reviews, and developmental feedback models."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, utcnow


class EmployeeGoal(Base, TimestampMixin):
    __tablename__ = "employee_goals"
    __table_args__ = (
        Index("ix_employee_goals_emp_status", "employee_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False)
    manager_employee_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employees.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="Role Delivery", nullable=False)
    target_metric: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    due_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="On Track", nullable=False)
    self_assessment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    training_module: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    training_progress_percent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    employee = relationship("Employee", foreign_keys=[employee_id], lazy="selectin")
    manager = relationship("Employee", foreign_keys=[manager_employee_id], lazy="selectin")


class PerformanceReview(Base, TimestampMixin):
    __tablename__ = "performance_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    review_period: Mapped[str] = mapped_column(String(40), nullable=False)  # e.g. 2026-Q4
    quality_rating: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-5
    self_assessment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    manager_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    development_plan: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Draft", nullable=False)
    finalized_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    employee = relationship("Employee", foreign_keys=[employee_id], lazy="selectin")
    reviewer = relationship("Employee", foreign_keys=[reviewer_employee_id], lazy="selectin")


class PerformanceFeedback(Base):
    __tablename__ = "performance_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True)
    author_employee_id: Mapped[int] = mapped_column(Integer, ForeignKey("employees.id"), nullable=False)
    goal_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employee_goals.id", ondelete="SET NULL"), nullable=True)
    feedback_type: Mapped[str] = mapped_column(String(40), default="Coaching", nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    employee = relationship("Employee", foreign_keys=[employee_id], lazy="selectin")
    author = relationship("Employee", foreign_keys=[author_employee_id], lazy="selectin")
