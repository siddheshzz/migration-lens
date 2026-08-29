"""
AI providers sub-package.

Contains concrete implementations of the ``AIAnalyzer`` protocol:
  - ``MockProvider`` — deterministic responses, no external API, used in CI.
  - ``WatsonxProvider`` — IBM watsonx.ai (optional dependency).
  - ``LocalProvider`` — local inference stub (optional dependency).

The core engine never imports from this package directly.
"""
