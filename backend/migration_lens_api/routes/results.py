"""
Results routes — retrieve detailed validation results.

Results are read-only views of completed validation runs stored in PostgreSQL.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/{run_id}")
async def get_results(run_id: str) -> dict[str, object]:
    """Get the full validation results for a completed run.

    Parameters
    ----------
    run_id:
        Run UUID.
    """
    raise NotImplementedError("get_results — implemented in Phase 7")


@router.get("/{run_id}/mismatches")
async def get_mismatches(
    run_id: str,
    field: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> dict[str, object]:
    """Get paginated field mismatches for a run.

    Parameters
    ----------
    run_id:
        Run UUID.
    field:
        Optional field name filter.
    page:
        Page number (1-based).
    page_size:
        Records per page.
    """
    raise NotImplementedError("get_mismatches — implemented in Phase 7")


@router.get("/{run_id}/missing")
async def get_missing_records(run_id: str) -> dict[str, object]:
    """Get records missing from the target.

    Parameters
    ----------
    run_id:
        Run UUID.
    """
    raise NotImplementedError("get_missing_records — implemented in Phase 7")
