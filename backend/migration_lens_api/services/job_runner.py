"""
JobRunner — runs validation jobs as FastAPI BackgroundTasks.

v1 uses FastAPI BackgroundTasks — no Celery until demonstrated necessary.
"""

from __future__ import annotations


class JobRunner:
    """Manage and execute validation jobs in the background.

    Uses FastAPI ``BackgroundTasks`` for v1. If job throughput requires it,
    this abstraction makes it straightforward to swap in Celery later.
    """

    def submit(self, run_id: str, config_yaml: str) -> None:
        """Submit a validation job for background execution.

        Parameters
        ----------
        run_id:
            Pre-generated UUID for this run.
        config_yaml:
            YAML configuration string.
        """
        raise NotImplementedError("JobRunner.submit() — implemented in Phase 7")

    def get_status(self, run_id: str) -> str:
        """Return the current status of a job.

        Parameters
        ----------
        run_id:
            Run UUID.

        Returns
        -------
        str
            One of: ``"pending"``, ``"running"``, ``"completed"``, ``"failed"``.
        """
        raise NotImplementedError("JobRunner.get_status() — implemented in Phase 7")
