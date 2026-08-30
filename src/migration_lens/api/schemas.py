"""
Pydantic request/response schemas for the Migration Lens API.

These are the API contract types — separate from the engine's internal models.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Request schemas
# ---------------------------------------------------------------------------

class ValidateRequest(BaseModel):
    """Request body for ``POST /api/v1/validate``.

    Attributes
    ----------
    config_yaml:
        Raw YAML config string (same format as a local ``*.yaml`` config file).
    """

    config_yaml: str = Field(..., description="Migration Lens YAML configuration.")


# ---------------------------------------------------------------------------
# Response schemas
# ---------------------------------------------------------------------------

class RunSummaryResponse(BaseModel):
    """Lightweight summary of a validation run (for list and status endpoints).

    Attributes
    ----------
    run_id:
        UUID identifying this run.
    config_name:
        Name from the YAML config.
    status:
        ``"pending"``, ``"running"``, ``"completed"``, or ``"failed"``.
    passed:
        Whether the run passed all checks. ``None`` if still running.
    source_count:
        Total source records.
    target_count:
        Total target records.
    mismatch_count:
        Field-level mismatches.
    quality_issue_count:
        Data-quality issues.
    relationship_issue_count:
        Referential integrity violations.
    error_message:
        Non-null only if status == ``"failed"``.
    created_at:
        UTC timestamp when the run was created.
    completed_at:
        UTC timestamp when the run completed, or ``None``.
    """

    run_id: str
    config_name: str
    status: str
    passed: bool | None = None
    source_count: int = 0
    target_count: int = 0
    mismatch_count: int = 0
    quality_issue_count: int = 0
    relationship_issue_count: int = 0
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


class ValidateResponse(BaseModel):
    """Response body for ``POST /api/v1/validate`` (accepted / background).

    Attributes
    ----------
    run_id:
        UUID assigned to this run.
    status:
        Always ``"pending"`` immediately after acceptance.
    message:
        Human-readable status message.
    """

    run_id: str
    status: str = "pending"
    message: str = "Validation run accepted."


class ResultResponse(BaseModel):
    """Full result response for ``GET /api/v1/runs/{run_id}/result``.

    Attributes
    ----------
    run_id:
        UUID identifying the run.
    status:
        Run status.
    result:
        Full ``ValidationResult`` dict (only present when status == ``"completed"``).
    """

    run_id: str
    status: str
    result: dict[str, Any] | None = None
    error_message: str | None = None


class HealthResponse(BaseModel):
    """Response for ``GET /api/v1/health``."""

    status: str = "ok"
    version: str
