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
