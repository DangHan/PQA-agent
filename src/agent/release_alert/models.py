"""
SQLAlchemy models for Release Alert and Validation Audit logging.
"""
import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, Integer, String, Text, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base class for SQLAlchemy models."""

    pass


class ValidationLog(Base):
    """
    Audit log for every validation run (Governance Phase 1).
    """

    __tablename__ = "validation_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False)
    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    release_name: Mapped[str] = mapped_column(String(255), nullable=False)
    executed_by: Mapped[str] = mapped_column(String(255), nullable=False)
    executed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    total_checks: Mapped[int] = mapped_column(Integer, default=0)
    failed_checks: Mapped[int] = mapped_column(Integer, default=0)
    health_score: Mapped[float] = mapped_column(Float, default=0.0)
    status: Mapped[str] = mapped_column(String(16), nullable=False)  # PASS / WARNING / FAIL
    email_sent: Mapped[bool] = mapped_column(Boolean, default=False)
    dismissed_by: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class ReleaseAlertLog(Base):
    """
    Log of sent release alert emails.
    """

    __tablename__ = "release_alert_log"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    project_name: Mapped[str] = mapped_column(String(255), nullable=False)
    release_name: Mapped[str] = mapped_column(String(255), nullable=False)
    health_score: Mapped[float] = mapped_column(Float, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), nullable=False)
    recipients: Mapped[str] = mapped_column(Text, nullable=False)  # JSON or comma-separated
    sent_by: Mapped[str] = mapped_column(String(255), nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reminder_scheduled: Mapped[bool] = mapped_column(Boolean, default=False)
    reminder_triggered: Mapped[bool] = mapped_column(Boolean, default=False)
    # Store payload for reminder resend (failed_items, cc, language)
    failed_items_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cc_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    language: Mapped[str] = mapped_column(String(8), default="vi")
