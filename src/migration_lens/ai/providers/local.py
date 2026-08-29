"""
LocalProvider — local inference AI provider stub.

Intended for offline use with locally-hosted models (e.g. Ollama, llama.cpp).
This is an optional dependency — install with:
  pip install "migration-lens[local]"

No external credentials required for local inference.
"""

from __future__ import annotations

from migration_lens.ai.schemas import AIResult, AISuggestion


class LocalProvider:
    """AI provider backed by a locally-running inference server.

    Parameters
    ----------
    base_url:
        Base URL of the local inference server. Default ``"http://localhost:11434"``.
    model:
        Model name to use. Default ``"llama3"``.
    max_tokens:
        Maximum tokens per request. Default 512.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "llama3",
        max_tokens: int = 512,
    ) -> None:
        self.base_url = base_url
        self.model = model
        self.max_tokens = max_tokens

    def analyze_mismatches(
        self,
        mismatches: list[dict[str, object]],
        context: dict[str, object],
    ) -> AIResult:
        """Call the local inference server to analyze mismatch clusters.

        Parameters
        ----------
        mismatches:
            Sampled mismatch clusters.
        context:
            Migration metadata.

        Returns
        -------
        AIResult
            AI-generated analysis.
        """
        raise NotImplementedError(
            "LocalProvider.analyze_mismatches() — implemented in Phase 9. "
            "Requires a running local inference server."
        )

    def suggest_transformations(
        self,
        mismatches: list[dict[str, object]],
        context: dict[str, object],
    ) -> list[AISuggestion]:
        """Call the local inference server for transformation suggestions.

        Parameters
        ----------
        mismatches:
            Sampled mismatch dicts.
        context:
            Migration metadata.

        Returns
        -------
        list[AISuggestion]
            Suggested YAML changes.
        """
        raise NotImplementedError(
            "LocalProvider.suggest_transformations() — implemented in Phase 9."
        )

    def explain_mismatch(
        self,
        key: str,
        field: str,
        source_value: str,
        target_value: str,
        context: dict[str, object],
    ) -> AIResult:
        """Call the local inference server to explain a single mismatch.

        Parameters
        ----------
        key:
            Record key.
        field:
            Field name.
        source_value:
            Source value (masked if PII).
        target_value:
            Target value (masked if PII).
        context:
            Migration metadata.

        Returns
        -------
        AIResult
            Natural-language explanation.
        """
        raise NotImplementedError(
            "LocalProvider.explain_mismatch() — implemented in Phase 9."
        )
