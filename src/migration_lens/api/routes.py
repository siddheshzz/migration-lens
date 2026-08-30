"""
API route handlers for Migration Lens.

All routes are thin wrappers around the engine — no reconciliation logic here.
"""

from __future__ import annotations

import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session

from migration_lens.api.database import get_db
from migration_lens.api.models import ValidationRun
from migration_lens.api.schemas import (
    HealthResponse,
    ResultResponse,
    RunSummaryResponse,
    ValidateRequest,
    ValidateResponse,
)

try:
    from importlib.metadata import version as _pkg_version

    _VERSION = _pkg_version("migration-lens")
except Exception:
    _VERSION = "0.1.0"

router = APIRouter()


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@router.get("/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    """Return API health status and engine version."""
    return HealthResponse(status="ok", version=_VERSION)


# ---------------------------------------------------------------------------
# Validate
# ---------------------------------------------------------------------------

@router.post("/validate", response_model=ValidateResponse, status_code=202, tags=["validation"])
def start_validation(
    request: ValidateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> ValidateResponse:
    """Accept a YAML config and start a validation run in the background.

    The run is immediately persisted with status ``"pending"`` and the
    ``run_id`` is returned. Poll ``GET /runs/{run_id}`` for status.
    """
    run = ValidationRun.new(
        config_name="unknown",  # updated once YAML is parsed
        config_yaml=request.config_yaml,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    background_tasks.add_task(_run_validation, run.run_id, request.config_yaml)

    return ValidateResponse(
        run_id=run.run_id,
        status="pending",
        message="Validation run accepted.",
    )


# ---------------------------------------------------------------------------
# Runs
# ---------------------------------------------------------------------------

@router.get("/runs", response_model=list[RunSummaryResponse], tags=["validation"])
def list_runs(
    limit: int = 20,
    offset: int = 0,
    db: Session = Depends(get_db),
) -> list[ValidationRun]:
    """Return a paginated list of recent validation runs."""
    return (
        db.query(ValidationRun)
        .order_by(ValidationRun.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


@router.get("/runs/{run_id}", response_model=RunSummaryResponse, tags=["validation"])
def get_run(run_id: str, db: Session = Depends(get_db)) -> ValidationRun:
    """Return summary metadata for a specific run."""
    run = db.query(ValidationRun).filter(ValidationRun.run_id == run_id).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return run


@router.get("/runs/{run_id}/result", response_model=ResultResponse, tags=["validation"])
def get_result(run_id: str, db: Session = Depends(get_db)) -> ResultResponse:
    """Return the full ``ValidationResult`` JSON for a completed run."""
    run = db.query(ValidationRun).filter(ValidationRun.run_id == run_id).first()
    if run is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    if run.status == "pending" or run.status == "running":
        return ResultResponse(run_id=run_id, status=run.status)
    if run.status == "failed":
        return ResultResponse(
            run_id=run_id, status="failed", error_message=run.error_message
        )
    return ResultResponse(run_id=run_id, status="completed", result=run.result_json)


# ---------------------------------------------------------------------------
# Background task
# ---------------------------------------------------------------------------

def _run_validation(run_id: str, config_yaml: str) -> None:
    """Execute the validation pipeline and persist results.

    This runs inside a FastAPI ``BackgroundTask`` — must be synchronous.
    Uses its own DB session (not the request session).
    """
    from migration_lens.api.database import _SessionLocal
    from migration_lens.engine.orchestrator import ValidationOrchestrator, load_config

    db = _SessionLocal()
    try:
        run = db.query(ValidationRun).filter(ValidationRun.run_id == run_id).first()
        if run is None:
            return

        run.status = "running"
        db.commit()

        # Write YAML to a temp file so load_config can resolve relative paths
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False, encoding="utf-8"
        ) as f:
            f.write(config_yaml)
            tmp_path = Path(f.name)

        try:
            config = load_config(tmp_path)
            run.config_name = config.name
            db.commit()

            result = ValidationOrchestrator(config).run()
            result_dict = json.loads(result.model_dump_json())

            run.status = "completed"
            run.passed = result.summary.passed
            run.source_count = result.summary.source_count
            run.target_count = result.summary.target_count
            run.mismatch_count = result.summary.mismatch_count
            run.quality_issue_count = result.summary.quality_issue_count
            run.relationship_issue_count = result.summary.relationship_issue_count
            run.result_json = result_dict
            run.completed_at = datetime.now(UTC)

        except Exception as exc:
            run.status = "failed"
            run.error_message = str(exc)
            run.completed_at = datetime.now(UTC)

        finally:
            tmp_path.unlink(missing_ok=True)

        db.commit()

    finally:
        db.close()
