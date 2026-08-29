"""
FastAPI application factory.

The API is a thin HTTP adapter over the Migration Lens engine.
Zero reconciliation logic lives in route handlers — they call
``ValidationOrchestrator`` and return results.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from migration_lens import __version__
from migration_lens_api.routes import ai, projects, reports, results, validations


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns
    -------
    FastAPI
        Configured application instance.
    """
    app = FastAPI(
        title="Migration Lens API",
        description=(
            "REST API for Migration Lens — configuration-driven data reconciliation "
            "and data-quality validation framework."
        ),
        version=__version__,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],  # Tightened in production via environment config
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(projects.router, prefix="/api/projects", tags=["projects"])
    app.include_router(
        validations.router, prefix="/api/validations", tags=["validations"]
    )
    app.include_router(results.router, prefix="/api/results", tags=["results"])
    app.include_router(reports.router, prefix="/api/reports", tags=["reports"])
    app.include_router(ai.router, prefix="/api/ai", tags=["ai"])

    @app.get("/health", tags=["health"])
    async def health() -> dict[str, str]:
        """Health check endpoint."""
        return {"status": "ok", "version": __version__}

    return app


app = create_app()
