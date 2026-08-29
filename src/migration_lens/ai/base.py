"""
AIAnalyzer Protocol — the only interface the core uses to access AI.

The core engine never imports any vendor-specific provider. All AI access
goes through this protocol. The concrete provider is injected at runtime.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from migration_lens.ai.schemas import AIResult, AISuggestion


@runtime_checkable
class AIAnalyzer(Protocol):
    """Protocol for AI advisory analysis.

    All concrete providers (``MockProvider``, ``WatsonxProvider``,
    ``LocalProvider``) must implement every method defined here.

    AI is advisory only — results carry ``human_approved=False`` until
    explicitly approved by a human operator.
    """

    def analyze_mismatches(
        self,
        mismatches: list[dict[str, object]],
        context: dict[str, object],
    ) -> AIResult:
        """Analyze a grouped sample of field mismatches and return root-cause insights.

        Parameters
        ----------
        mismatches:
            List of mismatch dicts (already sampled and clustered — never full dataset).
        context:
            Metadata about the migration (object type, config name, etc.).

        Returns
        -------
        AIResult
            Structured result containing analysis and suggestions.
        """
        ...

    def suggest_transformations(
        self,
        mismatches: list[dict[str, object]],
        context: dict[str, object],
    ) -> list[AISuggestion]:
        """Suggest YAML transformation rules that would resolve the mismatches.

        Parameters
        ----------
        mismatches:
            Sampled mismatch dicts.
        context:
            Migration metadata.

        Returns
        -------
        list[AISuggestion]
            Zero or more suggested configuration changes. All carry
            ``human_approved=False``.
        """
        ...

    def explain_mismatch(
        self,
        key: str,
        field: str,
        source_value: str,
        target_value: str,
        context: dict[str, object],
    ) -> AIResult:
        """Provide a natural-language explanation for a single field mismatch.

        Parameters
        ----------
        key:
            Composite key of the affected record.
        field:
            Field name where the mismatch occurred.
        source_value:
            Value from the source dataset.
        target_value:
            Value from the target dataset.
        context:
            Migration metadata.

        Returns
        -------
        AIResult
            Natural-language explanation with confidence score.
        """
        ...
