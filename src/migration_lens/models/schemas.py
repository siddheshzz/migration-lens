"""
API schemas — Pydantic models for FastAPI request/response serialization.

Separated from domain models to allow the API layer to evolve independently.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    """Request body for creating a new project.

    Attributes
    ----------
    name:
        Human-readable project name.
    description:
        Optional project description.
    """

    name: str
    description: str = ""


class ProjectResponse(BaseModel):
    """API response for a project.

    Attributes
    ----------
    project_id:
        Unique project identifier.
    name:
        Project name.
    description:
        Project description.
    created_at:
        UTC creation timestamp.
    """

    project_id: str
    name: str
    description: str
    created_at: datetime


class ValidationRunCreate(BaseModel):
    """Request body for triggering a new validation run.

    Attributes
    ----------
    project_id:
        Parent project identifier.
    config_yaml:
        YAML configuration string for the migration validation.
    """

    project_id: str
    config_yaml: str


class ValidationRunResponse(BaseModel):
    """API response for a validation run.

    Attributes
    ----------
    run_id:
        Unique run identifier.
    project_id:
        Parent project identifier.
    status:
        Run status: ``"pending"``, ``"running"``, ``"completed"``, ``"failed"``.
    created_at:
        UTC creation timestamp.
    completed_at:
        UTC completion timestamp. ``None`` if not yet finished.
    """

    run_id: str
    project_id: str
    status: str
    created_at: datetime
    completed_at: datetime | None = None


class HealthResponse(BaseModel):
    """API health-check response.

    Attributes
    ----------
    status:
        Always ``"ok"`` when healthy.
    version:
        Migration Lens engine version.
    """

    status: str = "ok"
    version: str
