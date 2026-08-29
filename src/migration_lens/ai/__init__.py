"""
AI sub-package.

Provides an optional advisory layer powered by a configurable AI provider.

The deterministic engine is fully functional with AI completely disabled.
AI results are advisory only — they never modify PASS/FAIL outcomes.
All AI access goes through the :class:`~migration_lens.ai.base.AIAnalyzer` protocol.

Provider isolation:
  - ``MockProvider`` — deterministic, no external API, used in all tests.
  - ``WatsonxProvider`` — IBM watsonx.ai, optional dependency.
  - ``LocalProvider`` — local inference stub, optional dependency.
"""
