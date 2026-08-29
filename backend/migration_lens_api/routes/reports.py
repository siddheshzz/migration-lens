"""
Reports routes — generate and download formatted reports.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/{run_id}/download")
async def download_report(
    run_id: str,
    format: str = "json",
) -> object:
    """Download a validation report in the specified format.

    Parameters
    ----------
    run_id:
        Run UUID.
    format:
        Report format: ``json``, ``csv``, ``excel``, ``html``.
    """
    raise NotImplementedError("download_report — implemented in Phase 7")
