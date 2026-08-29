"""
AI prompt templates.

All prompts are defined here as module-level constants and template functions.
Prompts never contain PII — only sampled, anonymized mismatch data.
"""

from __future__ import annotations


SYSTEM_PROMPT = """You are a data migration analysis assistant.
Your job is to identify patterns in field-level mismatches between source and target datasets
and suggest YAML configuration changes that would resolve them.

Rules:
- Be concise and technical.
- Only suggest deterministic, reversible transformations.
- Never suggest deleting or ignoring data.
- Confidence scores must reflect genuine uncertainty — do not inflate them.
- Output must be structured JSON matching the requested schema.
"""

MISMATCH_ANALYSIS_PROMPT_TEMPLATE = """Analyze the following field mismatch clusters from a data migration validation.

Migration context:
{context}

Mismatch clusters (sampled, not full dataset):
{clusters}

For each cluster, explain:
1. The most likely root cause.
2. A suggested YAML transformation rule that would fix it.
3. Your confidence that this suggestion is correct (0.0–1.0).

Respond with valid JSON matching this schema:
{{
  "analysis": "<overall summary>",
  "suggestions": [
    {{
      "suggestion_type": "transformation",
      "description": "<what this does>",
      "yaml_change": "<YAML snippet>",
      "confidence": 0.0
    }}
  ]
}}
"""

EXPLAIN_MISMATCH_PROMPT_TEMPLATE = """Explain why this field mismatch may have occurred.

Record key: {key}
Field: {field}
Source value: {source_value}
Target value: {target_value}

Migration context:
{context}

Provide a brief technical explanation. Do not include PII in your response.
"""


def build_analysis_prompt(context: dict[str, object], clusters: str) -> str:
    """Build the mismatch analysis prompt string.

    Parameters
    ----------
    context:
        Serialized migration metadata.
    clusters:
        JSON string of clustered mismatch samples.

    Returns
    -------
    str
        Formatted prompt ready to send to the AI provider.
    """
    return MISMATCH_ANALYSIS_PROMPT_TEMPLATE.format(
        context=context, clusters=clusters
    )


def build_explain_prompt(
    key: str,
    field: str,
    source_value: str,
    target_value: str,
    context: dict[str, object],
) -> str:
    """Build a mismatch explanation prompt string.

    Parameters
    ----------
    key:
        Composite key of the record.
    field:
        Field name.
    source_value:
        Source field value (must not contain PII).
    target_value:
        Target field value (must not contain PII).
    context:
        Migration metadata.

    Returns
    -------
    str
        Formatted prompt.
    """
    return EXPLAIN_MISMATCH_PROMPT_TEMPLATE.format(
        key=key,
        field=field,
        source_value=source_value,
        target_value=target_value,
        context=context,
    )
