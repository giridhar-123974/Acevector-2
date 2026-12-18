"""Data Subject Access Request (DSAR) and data source inventory models."""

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


class DataSource(Base, TimestampMixin):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(60), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    system_type: Mapped[str] = mapped_column(String(60), nullable=False)  # HRMS | Payroll | Identity | Ticketing | Email | LMS
    owner_department: Mapped[str] = mapped_column(String(60), nullable=False)
    owner_employee_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employees.id"), nullable=True)
    contains_pii: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    owner = relationship("Employee", foreign_keys=[owner_employee_id], lazy="selectin")


class DsarRequest(Base, TimestampMixin):
    __tablename__ = "dsar_requests"
    __table_args__ = (
        Index("ix_dsar_requests_subject_status", "subject_employee_id", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reference_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    subject_employee_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employees.id"), nullable=True)
    submitted_by_user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    subject_name: Mapped[str] = mapped_column(String(150), nullable=False)
    subject_email: Mapped[str] = mapped_column(String(255), nullable=False)
    request_category: Mapped[str] = mapped_column(
        String(60),
        nullable=False,
    )  # access | export | rectification | erasure_review | restriction
    jurisdiction: Mapped[str] = mapped_column(String(60), default="Configurable Default", nullable=False)
    legal_deadline_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    identity_verification_status: Mapped[str] = mapped_column(
        String(40),
        default="Pending",
        nullable=False,
    )  # Pending | Verified | Failed
    identity_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    identity_verified_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)

    status: Mapped[str] = mapped_column(
        String(50),
        default="Submitted",
        nullable=False,
    )  # Submitted | Identity Verification | Data Collection | Human Review | Redaction Applied | Approved for Delivery | Delivered | Closed | Rejected

    assigned_privacy_officer_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("employees.id"), nullable=True)
    data_owner_ids: Mapped[List[int]] = mapped_column(JSON, default=list, nullable=False)
    data_source_codes: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    collected_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    redaction_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    human_reviewed_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    human_reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    delivery_status: Mapped[str] = mapped_column(String(40), default="Not Delivered", nullable=False)
    delivery_channel: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    scope_details: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)

    subject_employee = relationship("Employee", foreign_keys=[subject_employee_id], lazy="selectin")
    assigned_privacy_officer = relationship("Employee", foreign_keys=[assigned_privacy_officer_id], lazy="selectin")
