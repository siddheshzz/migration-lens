"""
Configuration domain models.

All YAML configuration files are validated against these Pydantic models at
load time. Invalid configuration produces a clear error message before any
data is read.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator


class ConnectorType(StrEnum):
    """Supported data source connector types."""

    CSV = "csv"
    TSV = "tsv"
    XLSX = "xlsx"
    EXCEL = "excel"
    PARQUET = "parquet"
    SQL = "sql"
    POSTGRESQL = "postgresql"
    MYSQL = "mysql"
    SQLITE = "sqlite"
    SALESFORCE = "salesforce"


class AIMode(StrEnum):
    """AI advisory mode."""

    OFF = "off"
    ASSISTED = "assisted"
    AUTOMATIC = "automatic"


class TransformationType(StrEnum):
    """Supported transformation rule types."""

    VALUE_MAP = "value_map"
    DATE_FORMAT = "date_format"
    BOOLEAN_MAP = "boolean_map"
    TRIM = "trim"
    LOWERCASE = "lowercase"
    UPPERCASE = "uppercase"
    REGEX_REPLACE = "regex_replace"


class TransformationRule(BaseModel):
    """A single transformation applied to source values before comparison.

    Attributes
    ----------
    type:
        Transformation type (see :class:`TransformationType`).
    params:
        Type-specific parameters (e.g. ``value_map``, ``from_format``).
    """

    type: TransformationType
    params: dict[str, Any] = Field(default_factory=dict)
    strict: bool = False
    """When ``True``, values the rule cannot handle (an unmapped picklist value,
    an unparseable date) become null and are reported as ``transform_failed``
    instead of passing through unchanged."""


class FieldMapping(BaseModel):
    """Maps a source column to a target column, with optional transformations.

    Attributes
    ----------
    source:
        Column name in the source dataset.
    target:
        Column name in the target dataset.
    transformations:
        Ordered list of transformation rules applied to *source* before comparison.
    ignore_case:
        If ``True``, string comparison is case-insensitive. Default ``False``.
    ignore_whitespace:
        If ``True``, strip whitespace before comparison. Default ``True``.
    """

    source: str
    target: str
    transformations: list[TransformationRule] = Field(default_factory=list)
    ignore_case: bool = False
    ignore_whitespace: bool = True


class KeyConfig(BaseModel):
    """Composite key configuration.

    Attributes
    ----------
    source_fields:
        Ordered list of source column names that form the composite key.
    target_fields:
        Ordered list of target column names. Must have the same length as
        *source_fields*. Defaults to *source_fields* if not specified.
    separator:
        String used to join key components. Default ``"|"``.
    """

    source_fields: list[str]
    target_fields: list[str] | None = None
    separator: str = "|"
    source_transformations: dict[str, list[TransformationRule]] = Field(
        default_factory=dict
    )
    """Per-field rules applied to *source* key fields before the key is built
    (e.g. reformat ``DD/MM/YYYY`` dates to ``YYYY-MM-DD``)."""
    target_transformations: dict[str, list[TransformationRule]] = Field(
        default_factory=dict
    )
    """Per-field rules applied to *target* key fields before the key is built."""

    @field_validator("source_fields")
    @classmethod
    def source_fields_not_empty(cls, v: list[str]) -> list[str]:
        """Ensure at least one key field is specified."""
        if not v:
            raise ValueError("key.source_fields must contain at least one field.")
        return v


class SourceConfig(BaseModel):
    """Data source configuration.

    Attributes
    ----------
    type:
        Connector type (see :class:`ConnectorType`).
    path:
        File path for file-based connectors. Mutually exclusive with *connection*.
    connection:
        Connection string for database connectors. Must come from env vars.
    options:
        Connector-specific options (sheet name, delimiter, query, etc.).
    """

    type: ConnectorType
    path: str | None = None
    connection: str | None = None
    options: dict[str, Any] = Field(default_factory=dict)


class TargetConfig(SourceConfig):
    """Data target configuration (same shape as :class:`SourceConfig`)."""


class AIConfig(BaseModel):
    """Optional AI advisory configuration.

    Attributes
    ----------
    mode:
        AI mode. Default ``"off"``.
    provider:
        Provider name: ``"mock"``, ``"watsonx"``, ``"local"``.
    max_samples_per_group:
        Maximum mismatch examples to send per cluster. Default 10.
    max_requests_per_run:
        Hard cap on AI API calls per validation run. Default 20.
    max_output_tokens:
        Token limit per AI response. Default 512.
    """

    mode: AIMode = AIMode.OFF
    provider: str = "mock"
    max_samples_per_group: int = 10
    max_requests_per_run: int = 20
    max_output_tokens: int = 512


class RelationshipConfig(BaseModel):
    """A single referential integrity rule.

    Attributes
    ----------
    name:
        Human-readable description (e.g. ``"Contact → Account"``).
    foreign_key:
        Column in this dataset that holds the foreign key value.
    reference_dataset:
        Name of the dataset being referenced. Must match a key in the
        ``reference_datasets`` dict passed to :class:`RelationshipValidator`.
    reference_column:
        Column in the referenced dataset that the foreign key points to
        (e.g. ``"Id"``).
    severity:
        ``"error"`` or ``"warning"``. Default ``"error"``.
    on_missing:
        Alias for *severity* kept for YAML compatibility. Default ``"error"``.
    """

    name: str = ""
    foreign_key: str
    reference_dataset: str
    reference_column: str = "Id"
    severity: str = "error"
    on_missing: str = "error"


class QualityRuleConfig(BaseModel):
    """Data-quality rule configuration.

    Attributes
    ----------
    required_fields:
        Fields that must not be null/empty in the target dataset.
    unique_fields:
        Fields whose values must be unique in the target dataset.
    detect_encoding_anomalies:
        If ``True``, scan string columns for BOM markers, control characters,
        and zero-width spaces. Default ``False``.
    format_rules:
        Mapping of column name → format descriptor. Supported formats:
        ``{"type": "email"}``, ``{"type": "date", "format": "%Y-%m-%d"}``,
        ``{"type": "enum", "values": ["A", "B"]}``,
        ``{"type": "regex", "pattern": "..."}``.
    """

    required_fields: list[str] = Field(default_factory=list)
    unique_fields: list[str] = Field(default_factory=list)
    detect_encoding_anomalies: bool = False
    format_rules: dict[str, dict[str, object]] = Field(default_factory=dict)


class MigrationConfig(BaseModel):
    """Root configuration model for a migration validation run.

    Parsed from a YAML file. All fields are validated at load time.

    Attributes
    ----------
    name:
        Human-readable name for this migration object (e.g. ``"Contact"``)
    source:
        Source data configuration.
    target:
        Target data configuration.
    key:
        Composite key configuration.
    field_mappings:
        Field mapping and transformation rules.
    ai:
        Optional AI configuration. Disabled by default.
    quality:
        Optional data-quality rule configuration.
    trim_whitespace:
        Pre-process all string fields by stripping whitespace. Default ``True``.
    """

    name: str
    source: SourceConfig
    target: TargetConfig
    key: KeyConfig
    field_mappings: list[FieldMapping] = Field(default_factory=list)
    ai: AIConfig = Field(default_factory=AIConfig)
    quality: QualityRuleConfig = Field(default_factory=QualityRuleConfig)
    relationships: list[RelationshipConfig] = Field(default_factory=list)
    trim_whitespace: bool = True
