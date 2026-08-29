"""
AI result and suggestion Pydantic models.

All AI outputs carry provenance (provider, model, confidence) and are marked
``human_approved=False`` until a human explicitly approves them through the UI.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class AISuggestion(BaseModel):
    """A single AI-generated configuration suggestion.

    Attributes
    ----------
    suggestion_id:
        Unique identifier for this suggestion.
    suggestion_type:
        Category: ``"transformation"``, ``"quality_rule"``, ``"config_change"``.
    description:
        Human-readable description of what this suggestion does.
    yaml_change:
        Proposed YAML fragment to add/modify in the config.
    confidence:
        Provider confidence score in [0.0, 1.0].
    provider:
        Provider name: ``"mock"``, ``"watsonx"``, ``"local"``.
    model:
        Model identifier used to generate this suggestion.
    human_approved:
        Always ``False`` until approved via the UI. Never auto-set to ``True``.
    created_at:
        UTC timestamp of suggestion creation.
    """

    suggestion_id: str
    suggestion_type: str
    description: str
    yaml_change: str
    confidence: float = Field(ge=0.0, le=1.0)
    provider: str
    model: str
    human_approved: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)


class AIResult(BaseModel):
    """Container for AI advisory analysis results.

    Attributes
    ----------
    analysis:
        Natural-language analysis text.
    suggestions:
        Zero or more configuration suggestions.
    provider:
        Provider name used.
    model:
        Model identifier used.
    confidence:
        Overall confidence in [0.0, 1.0].
    token_count:
        Approximate tokens consumed (for cost tracking).
    human_approved:
        Always ``False`` — AI results are never auto-approved.
    generated_at:
        UTC timestamp.
    """

    analysis: str
    suggestions: list[AISuggestion] = Field(default_factory=list)
    provider: str
    model: str
    confidence: float = Field(ge=0.0, le=1.0)
    token_count: int = 0
    human_approved: bool = False
    generated_at: datetime = Field(default_factory=datetime.utcnow)
