"""
QualityEngine — orchestrates all configured data-quality rules.

Runs NullChecker, DuplicateValueChecker, EncodingChecker, and FormatChecker
against the target dataset. Returns a list of :class:`QualityIssue` objects.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import polars as pl


@dataclass
class QualityIssue:
    """A single data-quality violation found in the target dataset.

    Attributes
    ----------
    rule_type:
        Category: ``"null"``, ``"duplicate"``, ``"encoding"``, ``"format"``.
    column:
        Column where the issue was found.
    description:
        Human-readable description.
    affected_count:
        Number of rows affected.
    sample_values:
        Up to 5 example values illustrating the issue.
    severity:
        ``"error"`` or ``"warning"``.
    """

    rule_type: str
    column: str
    description: str
    affected_count: int
    sample_values: list[str] = field(default_factory=list)
    severity: str = "error"


class QualityEngine:
    """Orchestrate all data-quality rules and return aggregated issues.

    Parameters
    ----------
    required_fields:
        Fields that must not be null/empty.
    unique_fields:
        Fields whose values must be unique.
    detect_encoding_anomalies:
        If True, run encoding checks on all string columns.
    format_rules:
        Dict mapping column name → format config (email, phone, date, enum).
    """

    def __init__(
        self,
        required_fields: list[str] | None = None,
        unique_fields: list[str] | None = None,
        detect_encoding_anomalies: bool = False,
        format_rules: dict[str, dict[str, object]] | None = None,
    ) -> None:
        self.required_fields = required_fields or []
        self.unique_fields = unique_fields or []
        self.detect_encoding_anomalies = detect_encoding_anomalies
        self.format_rules = format_rules or {}

    def run(self, df: pl.DataFrame) -> list[QualityIssue]:
        """Execute all configured quality rules against *df*.

        Parameters
        ----------
        df:
            Target DataFrame to validate.

        Returns
        -------
        list[QualityIssue]
            All issues found. Empty list means the dataset passed all rules.
        """
        from migration_lens.quality.duplicates import DuplicateValueChecker
        from migration_lens.quality.encoding import EncodingChecker
        from migration_lens.quality.formats import FormatChecker
        from migration_lens.quality.nulls import NullChecker

        issues: list[QualityIssue] = []

        if self.required_fields:
            issues.extend(NullChecker(self.required_fields).check(df))

        if self.unique_fields:
            issues.extend(DuplicateValueChecker(self.unique_fields).check(df))

        if self.detect_encoding_anomalies:
            issues.extend(EncodingChecker().check(df))

        if self.format_rules:
            issues.extend(FormatChecker(self.format_rules).check(df))

        return issues
