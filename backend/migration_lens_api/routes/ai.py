"""
AI routes — advisory analysis endpoints.

AI results are always marked ``human_approved=False``. They never modify
PASS/FAIL outcomes from the deterministic engine.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.post("/analyze/{run_id}")
async def analyze_run(run_id: str) -> dict[str, object]:
    """Trigger AI analysis of mismatches from a completed run.

    Parameters
    ----------
    run_id:
        Run UUID.

    Returns
    -------
    dict[str, object]
        AI analysis result. ``human_approved=False``.
    """
    raise NotImplementedError("analyze_run — implemented in Phase 9")


@router.get("/explain/{run_id}/{field}")
async def explain_mismatch(run_id: str, field: str, key: str) -> dict[str, object]:
    """Get an AI explanation for a specific field mismatch.

    Parameters
    ----------
    run_id:
        Run UUID.
    field:
        Field name.
    key:
        Record composite key.
    """
    raise NotImplementedError("explain_mismatch — implemented in Phase 9")


@router.post("/suggestions/{suggestion_id}/approve")
async def approve_suggestion(suggestion_id: str) -> dict[str, object]:
    """Mark an AI suggestion as human-approved.

    This writes an audit log entry. Approved suggestions produce a downloadable
    config change — they are never auto-applied.

    Parameters
    ----------
    suggestion_id:
        Suggestion UUID.
    """
    raise NotImplementedError("approve_suggestion — implemented in Phase 10")


@router.post("/suggestions/{suggestion_id}/reject")
async def reject_suggestion(suggestion_id: str) -> dict[str, object]:
    """Mark an AI suggestion as rejected.

    Parameters
    ----------
    suggestion_id:
        Suggestion UUID.
    """
    raise NotImplementedError("reject_suggestion — implemented in Phase 10")
