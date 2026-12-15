"""
Result domain models.

Structured output types produced by the deterministic engine. These are
serialized to JSON as the canonical output format. All other reporters
(CSV, XLSX, HTML) are views derived from these models.
"""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, Field


class FieldMismatch(BaseModel):
    """A single field-level value difference between a matched source/target record.

    Attributes
    ----------
    key:
        Composite key identifying the matched record pair.
    field:
        Field name (target column name).
    source_value:
        Raw value from the source dataset.
    target_value:
        Value from the target dataset.
    expected_value:
        Source value after applying all transformation rules (what the target should be).
    mismatch_type:
        Category: ``"value_mismatch"``, ``"type_mismatch"``, ``"null_mismatch"``,
        ``"transform_failed"`` (a strict rule could not convert the source value).
    """

    key: str
    field: str
    source_value: str | None
    target_value: str | None
    expected_value: str | None
    mismatch_type: str


class RecordMatch(BaseModel):
    """Metadata for a single matched record pair.

    Attributes
    ----------
    key:
        Composite key.
    field_mismatches:
        List of field-level differences for this record pair.
    is_clean:
        ``True`` if all field mappings matched without differences.
    """

    key: str
    field_mismatches: list[FieldMismatch] = Field(default_factory=list)
    is_clean: bool = True


class ValidationSummary(BaseModel):
    """High-level counts for a validation run.

    Attributes
    ----------
    source_count:
        Total source records.
    target_count:
        Total target records.
    matched_count:
        Records matched by composite key.
    missing_count:
        Records present in source but absent from target.
    extra_count:
        Records present in target but absent from source.
    duplicate_count_source:
        Records with non-unique composite keys in source.
    duplicate_count_target:
        Records with non-unique composite keys in target.
    mismatch_count:
        Total field-level mismatches across all matched records.
    quality_issue_count:
        Total data-quality issues detected.
    relationship_issue_count:
        Total referential integrity violations.
    passed:
        ``True`` if source_count == matched_count and mismatch_count == 0.
    """

    source_count: int = 0
    target_count: int = 0
    matched_count: int = 0
    missing_count: int = 0
    extra_count: int = 0
    duplicate_count_source: int = 0
    duplicate_count_target: int = 0
    mismatch_count: int = 0
    quality_issue_count: int = 0
    relationship_issue_count: int = 0
    passed: bool = False


class ValidationResult(BaseModel):
    """Complete output of a single validation run.

    Attributes
    ----------
    run_id:
        Unique identifier for this run (UUID).
    config_name:
        Name from the :class:`~migration_lens.models.config.MigrationConfig`.
    summary:
        High-level counts.
    field_mismatches:
        All field-level mismatches.
    missing_records:
        Source records absent from the target (serialized as dicts).
    extra_records:
        Target records absent from the source (serialized as dicts).
    duplicate_keys_source:
        Source records with non-unique keys.
    duplicate_keys_target:
        Target records with non-unique keys.
    quality_issues:
        Data-quality issues.
    relationship_issues:
        Referential integrity violations.
    engine_version:
        Migration Lens version string.
    started_at:
        UTC timestamp when the run started.
    completed_at:
        UTC timestamp when the run completed.
    """

    run_id: str
    config_name: str
    summary: ValidationSummary = Field(default_factory=ValidationSummary)
    field_mismatches: list[FieldMismatch] = Field(default_factory=list)
    missing_records: list[dict[str, object]] = Field(default_factory=list)
    extra_records: list[dict[str, object]] = Field(default_factory=list)
    duplicate_keys_source: list[dict[str, object]] = Field(default_factory=list)
    duplicate_keys_target: list[dict[str, object]] = Field(default_factory=list)
    quality_issues: list[dict[str, object]] = Field(default_factory=list)
    relationship_issues: list[dict[str, object]] = Field(default_factory=list)
    engine_version: str = ""
    started_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    completed_at: datetime | None = None
