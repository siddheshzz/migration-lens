"""
Persistence — SQLAlchemy-backed storage for projects, runs, summaries, and AI suggestions.

PostgreSQL stores: projects, validation_runs, result_summaries, ai_suggestions, audit_log.
Full source/target row data is NOT stored here — use file/object storage for large datasets.
All schema migrations use Alembic — no raw CREATE TABLE in application code.
"""

from __future__ import annotations


class PersistenceLayer:
    """Read/write persistence for Migration Lens metadata.

    Parameters
    ----------
    database_url:
        SQLAlchemy async database URL. Must come from environment variables.
    """

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url

    async def save_run(self, run: dict[str, object]) -> None:
        """Persist a new validation run record.

        Parameters
        ----------
        run:
            Run metadata dict.
        """
        raise NotImplementedError("PersistenceLayer.save_run() — implemented in Phase 7")

    async def update_run_status(self, run_id: str, status: str) -> None:
        """Update the status of an existing run.

        Parameters
        ----------
        run_id:
            Run UUID.
        status:
            New status string.
        """
        raise NotImplementedError(
            "PersistenceLayer.update_run_status() — implemented in Phase 7"
        )

    async def save_result_summary(
        self, run_id: str, summary: dict[str, object]
    ) -> None:
        """Persist a high-level result summary.

        Parameters
        ----------
        run_id:
            Run UUID.
        summary:
            Serialized ``ValidationSummary`` dict.
        """
        raise NotImplementedError(
            "PersistenceLayer.save_result_summary() — implemented in Phase 7"
        )
