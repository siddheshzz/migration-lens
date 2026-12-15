"""
FastAPI application entry point.

Usage (development):
    uvicorn migration_lens.api.main:app --reload --port 8000

Usage (Docker):
    CMD ["uvicorn", "migration_lens.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from migration_lens.api.database import create_tables
from migration_lens.api.routes import router
from migration_lens.api.workspace import router as workspace_router

app = FastAPI(
    title="Migration Lens API",
    description=(
        "Configuration-driven data reconciliation and data-quality validation. "
        "The deterministic engine is authoritative — AI is advisory only."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # tighten in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    """Create database tables on startup (idempotent)."""
    create_tables()


app.include_router(router, prefix="/api/v1")
app.include_router(workspace_router, prefix="/api/v1")


# ---------------------------------------------------------------------------
# Serve the built web UI (frontend/dist) from the same process, if present.
# `npm run build` in frontend/ then `uvicorn migration_lens.api.main:app`
# gives one URL for UI + API. In development use `npm run dev` instead.
# ---------------------------------------------------------------------------
def _mount_frontend() -> None:
    import os
    from pathlib import Path

    from fastapi.staticfiles import StaticFiles

    dist = Path(
        os.environ.get(
            "MIGRATION_LENS_FRONTEND_DIST",
            Path(__file__).resolve().parents[3] / "frontend" / "dist",
        )
    )
    if (dist / "index.html").is_file():
        app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")


_mount_frontend()
