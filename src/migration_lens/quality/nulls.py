"""
NullChecker — detects null and empty values in required fields.

All checks use Polars vectorized operations — no row iteration.
"""

from __future__ import annotations

import polars as pl

from migration_lens.quality.rules import QualityIssue


class NullChecker:
    """Check for null and empty string values in required fields.

    Parameters
    ----------
    required_fields:
        Column names that must not be null or empty.
    """

    def __init__(self, required_fields: list[str]) -> None:
        self.required_fields = required_fields

    def check(self, df: pl.DataFrame) -> list[QualityIssue]:
        """Return one QualityIssue per field that has null or empty values.

        Parameters
        ----------
        df:
            DataFrame to inspect (typically the target dataset).

        Returns
        -------
        list[QualityIssue]
            One issue per column/violation type combination.
        """
        issues: list[QualityIssue] = []
        for field in self.required_fields:
            if field not in df.columns:
                continue
            col = df[field]

            # Null check
            null_count = col.null_count()
            if null_count > 0:
                issues.append(
                    QualityIssue(
                        rule_type="null",
                        column=field,
                        description=f"Field '{field}' has {null_count} null value(s).",
                        affected_count=null_count,
                        sample_values=[],
                        severity="error",
                    )
                )

            # Empty string check (string columns only)
            if col.dtype == pl.Utf8 or col.dtype == pl.String:
                empty_mask = col.str.strip_chars().eq("") & col.is_not_null()
                empty_count = empty_mask.sum()
                if empty_count > 0:
                    issues.append(
                        QualityIssue(
                            rule_type="null",
                            column=field,
                            description=f"Field '{field}' has {empty_count} empty string value(s).",
                            affected_count=int(empty_count),
                            sample_values=[],
                            severity="error",
                        )
                    )

        return issues
