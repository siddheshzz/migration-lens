"""
AI analyzer — mismatch clustering and advisory result generation.

The ``MismatchClusterer`` groups field mismatches by pattern before sending
to AI, reducing token cost and improving result quality. Clustering uses
Polars group-by — no LLM involvement at this stage.
"""

from __future__ import annotations

import polars as pl

from migration_lens.ai.base import AIAnalyzer
from migration_lens.ai.schemas import AIResult, AISuggestion


class MismatchClusterer:
    """Group field mismatches by pattern for efficient AI analysis.

    Parameters
    ----------
    max_samples_per_group:
        Maximum number of mismatch examples to include per cluster.
        Default 10.
    """

    def __init__(self, max_samples_per_group: int = 10) -> None:
        self.max_samples_per_group = max_samples_per_group

    def cluster(self, mismatches_df: pl.DataFrame) -> list[dict[str, object]]:
        """Group mismatches by field and mismatch_type.

        Parameters
        ----------
        mismatches_df:
            DataFrame with columns: ``__key__``, ``field``, ``source_value``,
            ``target_value``, ``mismatch_type``.

        Returns
        -------
        list[dict[str, object]]
            Clustered mismatch groups, each with sampled examples.
        """
        raise NotImplementedError(
            "MismatchClusterer.cluster() — implemented in Phase 9"
        )


class AdvisoryAnalyzer:
    """Coordinate mismatch clustering and AI provider calls.

    Parameters
    ----------
    provider:
        Concrete ``AIAnalyzer`` implementation (mock, watsonx, local).
    max_requests_per_run:
        Hard cap on AI API calls per validation run. Default 20.
    max_output_tokens:
        Token limit per AI response. Default 512.
    """

    def __init__(
        self,
        provider: AIAnalyzer,
        max_requests_per_run: int = 20,
        max_output_tokens: int = 512,
    ) -> None:
        self.provider = provider
        self.max_requests_per_run = max_requests_per_run
        self.max_output_tokens = max_output_tokens

    def run_analysis(
        self,
        mismatches_df: pl.DataFrame,
        context: dict[str, object],
    ) -> AIResult:
        """Cluster mismatches then call the AI provider for analysis.

        Parameters
        ----------
        mismatches_df:
            Full mismatch DataFrame from the engine.
        context:
            Migration metadata dict.

        Returns
        -------
        AIResult
            Advisory result. ``human_approved=False`` until explicitly approved.
        """
        raise NotImplementedError(
            "AdvisoryAnalyzer.run_analysis() — implemented in Phase 9"
        )

    def get_suggestions(
        self,
        mismatches_df: pl.DataFrame,
        context: dict[str, object],
    ) -> list[AISuggestion]:
        """Return transformation suggestions for the given mismatches.

        Parameters
        ----------
        mismatches_df:
            Full mismatch DataFrame.
        context:
            Migration metadata dict.

        Returns
        -------
        list[AISuggestion]
            Suggested YAML changes. All ``human_approved=False``.
        """
        raise NotImplementedError(
            "AdvisoryAnalyzer.get_suggestions() — implemented in Phase 9"
        )
