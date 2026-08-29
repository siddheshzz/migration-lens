"""
MockProvider — deterministic AI provider for testing.

Returns fixture responses without any external API calls.
All CI tests use this provider exclusively.

MockProvider is the only provider that must be importable without optional dependencies.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from migration_lens.ai.schemas import AIResult, AISuggestion


class MockProvider:
    """Deterministic AI provider that returns pre-defined fixture responses.

    Used in all tests and CI. Requires no external API keys or credentials.
    Responses are deterministic — identical inputs always produce identical outputs.

    Parameters
    ----------
    confidence:
        Fixed confidence value returned in all results. Default 0.85.
    model:
        Model name string to include in results. Default ``"mock-v1"``.
    """

    def __init__(self, confidence: float = 0.85, model: str = "mock-v1") -> None:
        self.confidence = confidence
        self.model = model

    def analyze_mismatches(
        self,
        mismatches: list[dict[str, object]],
        context: dict[str, object],
    ) -> AIResult:
        """Return a deterministic fixture AIResult.

        Parameters
        ----------
        mismatches:
            Mismatch sample (ignored by mock — returns fixture response).
        context:
            Migration context (ignored by mock).

        Returns
        -------
        AIResult
            Deterministic fixture result.
        """
        return AIResult(
            analysis=(
                "Mock analysis: detected potential date format difference "
                "between source and target. Suggest adding a date_format "
                "transformation rule."
            ),
            suggestions=[
                AISuggestion(
                    suggestion_id=str(uuid.uuid4()),
                    suggestion_type="transformation",
                    description="Normalize date format from MM/DD/YYYY to YYYY-MM-DD",
                    yaml_change=(
                        "transformations:\n"
                        "  - type: date_format\n"
                        "    from_format: '%m/%d/%Y'\n"
                        "    to_format: '%Y-%m-%d'"
                    ),
                    confidence=self.confidence,
                    provider="mock",
                    model=self.model,
                )
            ],
            provider="mock",
            model=self.model,
            confidence=self.confidence,
            token_count=0,
            generated_at=datetime(2024, 1, 1, 0, 0, 0),
        )

    def suggest_transformations(
        self,
        mismatches: list[dict[str, object]],
        context: dict[str, object],
    ) -> list[AISuggestion]:
        """Return a single deterministic fixture suggestion.

        Parameters
        ----------
        mismatches:
            Ignored by mock.
        context:
            Ignored by mock.

        Returns
        -------
        list[AISuggestion]
            One fixture suggestion.
        """
        return self.analyze_mismatches(mismatches, context).suggestions

    def explain_mismatch(
        self,
        key: str,
        field: str,
        source_value: str,
        target_value: str,
        context: dict[str, object],
    ) -> AIResult:
        """Return a deterministic fixture explanation.

        Parameters
        ----------
        key:
            Record key.
        field:
            Field name.
        source_value:
            Source value.
        target_value:
            Target value.
        context:
            Migration metadata.

        Returns
        -------
        AIResult
            Deterministic fixture explanation.
        """
        return AIResult(
            analysis=(
                f"Mock explanation: field '{field}' differs between source "
                f"('{source_value}') and target ('{target_value}'). "
                "This is likely a format normalization issue."
            ),
            suggestions=[],
            provider="mock",
            model=self.model,
            confidence=self.confidence,
            token_count=0,
            generated_at=datetime(2024, 1, 1, 0, 0, 0),
        )
