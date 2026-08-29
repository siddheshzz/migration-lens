"""
WatsonxProvider — IBM watsonx.ai AI provider.

This is an optional dependency. The core engine never imports this module.
All credentials come from environment variables — never hardcoded.

Required environment variables:
  - WATSONX_API_KEY
  - WATSONX_PROJECT_ID
  - WATSONX_URL
  - WATSONX_MODEL_ID

Install the optional dependency:
  pip install "migration-lens[watsonx]"
"""

from __future__ import annotations

import os

from migration_lens.ai.schemas import AIResult, AISuggestion


class WatsonxProvider:
    """AI provider backed by IBM watsonx.ai foundation models.

    All credentials are read from environment variables at instantiation time.
    No credentials are ever stored in configuration files or source code.

    Parameters
    ----------
    model_id:
        Watsonx model ID. Falls back to ``WATSONX_MODEL_ID`` env var.
    max_tokens:
        Maximum tokens per request. Default 512.
    """

    def __init__(
        self,
        model_id: str | None = None,
        max_tokens: int = 512,
    ) -> None:
        self.api_key = os.environ.get("WATSONX_API_KEY", "")
        self.project_id = os.environ.get("WATSONX_PROJECT_ID", "")
        self.url = os.environ.get("WATSONX_URL", "")
        self.model_id = model_id or os.environ.get(
            "WATSONX_MODEL_ID", "ibm/granite-13b-chat-v2"
        )
        self.max_tokens = max_tokens

    def analyze_mismatches(
        self,
        mismatches: list[dict[str, object]],
        context: dict[str, object],
    ) -> AIResult:
        """Call watsonx.ai to analyze mismatch clusters.

        Parameters
        ----------
        mismatches:
            Sampled mismatch clusters (never full dataset).
        context:
            Migration metadata.

        Returns
        -------
        AIResult
            AI-generated analysis. ``human_approved=False``.
        """
        raise NotImplementedError(
            "WatsonxProvider.analyze_mismatches() — implemented in Phase 9. "
            "Requires: pip install 'migration-lens[watsonx]'"
        )

    def suggest_transformations(
        self,
        mismatches: list[dict[str, object]],
        context: dict[str, object],
    ) -> list[AISuggestion]:
        """Call watsonx.ai to generate transformation suggestions.

        Parameters
        ----------
        mismatches:
            Sampled mismatch dicts.
        context:
            Migration metadata.

        Returns
        -------
        list[AISuggestion]
            Suggested YAML changes. All ``human_approved=False``.
        """
        raise NotImplementedError(
            "WatsonxProvider.suggest_transformations() — implemented in Phase 9."
        )

    def explain_mismatch(
        self,
        key: str,
        field: str,
        source_value: str,
        target_value: str,
        context: dict[str, object],
    ) -> AIResult:
        """Call watsonx.ai to explain a single field mismatch.

        Parameters
        ----------
        key:
            Record composite key.
        field:
            Field name.
        source_value:
            Source value (must be masked if PII).
        target_value:
            Target value (must be masked if PII).
        context:
            Migration metadata.

        Returns
        -------
        AIResult
            Natural-language explanation.
        """
        raise NotImplementedError(
            "WatsonxProvider.explain_mismatch() — implemented in Phase 9."
        )
