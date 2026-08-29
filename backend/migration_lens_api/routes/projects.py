"""
Projects routes — CRUD for migration projects.

Projects are the top-level organizational unit. Each project contains
one or more validation runs.
"""

from __future__ import annotations

from fastapi import APIRouter

router = APIRouter()


@router.get("/")
async def list_projects() -> list[dict[str, object]]:
    """List all projects.

    Returns
    -------
    list[dict[str, object]]
        List of project summaries.
    """
    raise NotImplementedError("list_projects — implemented in Phase 7")


@router.post("/")
async def create_project(body: dict[str, object]) -> dict[str, object]:
    """Create a new project.

    Parameters
    ----------
    body:
        Project creation payload (name, description).

    Returns
    -------
    dict[str, object]
        Created project.
    """
    raise NotImplementedError("create_project — implemented in Phase 7")


@router.get("/{project_id}")
async def get_project(project_id: str) -> dict[str, object]:
    """Get a single project by ID.

    Parameters
    ----------
    project_id:
        Project UUID.
    """
    raise NotImplementedError("get_project — implemented in Phase 7")
