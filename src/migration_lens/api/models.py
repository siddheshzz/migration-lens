"""
SQLAlchemy ORM models for the Migration Lens API.

Stores run metadata and result summaries — NOT the raw source/target row data.
Full ValidationResult JSON is stored as a JSONB column for easy retrieval.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class ValidationRun(Base):
    """Metadata record for a single validation run.

    Attributes
    ----------
    id:
        Auto-incremented primary key.
    run_id:
        UUID4 string matching the ``ValidationResult.run_id``.
    config_name:
        Name from the YAML config (e.g. ``"Contact"``).
    status:
        ``"pending"``, ``"running"``, ``"completed"``, ``"failed"``.
    config_yaml:
        Raw YAML config text submitted with the run request.
    result_json:
        Full ``ValidationResult`` serialized to JSON (JSONB in PostgreSQL).
    passed:
        Whether the run passed all checks.
    source_count:
        Total source records.
    target_count:
        Total target records.
    mismatch_count:
        Total field-level mismatches.
    quality_issue_count:
        Total data-quality issues.
    relationship_issue_count:
        Total referential integrity violations.
    error_message:
        Set if status == "failed".
    created_at:
        UTC timestamp when the run was created.
    completed_at:
        UTC timestamp when the run completed (or None if still running).
    """

    __tablename__ = "validation_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[str] = mapped_column(String(36), unique=True, nullable=False, index=True)
    config_name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    config_yaml: Mapped[str | None] = mapped_column(Text, nullable=True)
    result_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    source_count: Mapped[int] = mapped_column(Integer, default=0)
    target_count: Mapped[int] = mapped_column(Integer, default=0)
    mismatch_count: Mapped[int] = mapped_column(Integer, default=0)
    quality_issue_count: Mapped[int] = mapped_column(Integer, default=0)
    relationship_issue_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @classmethod
    def new(cls, config_name: str, config_yaml: str | None = None) -> "ValidationRun":
        """Create a new ValidationRun in ``pending`` status."""
        return cls(
            run_id=str(uuid.uuid4()),
            config_name=config_name,
            status="pending",
            config_yaml=config_yaml,
        )
