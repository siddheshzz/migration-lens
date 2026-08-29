"""
Validations routes — trigger and monitor validation runs.

Route handlers call ``ValidationOrchestrator`` — they never re-implement
matching, comparison, or quality logic.
"""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks

router = APIRouter()


@router.post("/")
async def start_validation(
    body: dict[str, object],
    background_tasks: BackgroundTasks,
) -> dict[str, object]:
    """Trigger a new validation run as a background task.

    Parameters
    ----------
    body:
        ``ValidationRunCreate`` payload.
    background_tasks:
        FastAPI background tasks manager.

    Returns
    -------
    dict[str, object]
        Run ID and initial status ``"pending"``.
    """
    raise NotImplementedError("start_validation — implemented in Phase 7")


@router.get("/{run_id}")
async def get_validation_run(run_id: str) -> dict[str, object]:
    """Get the status and summary of a validation run.

    Parameters
    ----------
    run_id:
        Run UUID.
    """
    raise NotImplementedError("get_validation_run — implemented in Phase 7")


@router.get("/{run_id}/status")
async def get_validation_status(run_id: str) -> dict[str, object]:
    """Poll the status of a running validation.

    Parameters
    ----------
    run_id:
        Run UUID.
    """
    raise NotImplementedError("get_validation_status — implemented in Phase 7")
