"""
DuplicateValueChecker — detects non-unique values in fields declared unique.

All checks use Polars group_by — no row iteration.
"""

from __future__ import annotations

import polars as pl

from migration_lens.quality.rules import QualityIssue


class DuplicateValueChecker:
    """Detect duplicate values in fields that should be unique.

    Parameters
    ----------
    unique_fields:
        Column names whose values must be unique across the dataset.
    """

    def __init__(self, unique_fields: list[str]) -> None:
        self.unique_fields = unique_fields

    def check(self, df: pl.DataFrame) -> list[QualityIssue]:
        """Return QualityIssue for each field that contains duplicate values.

        Parameters
        ----------
        df:
            DataFrame to inspect.

        Returns
        -------
        list[QualityIssue]
            One issue per field with duplicates, listing up to 5 example values.
        """
        issues: list[QualityIssue] = []
        for field in self.unique_fields:
            if field not in df.columns:
                continue

            # Count occurrences per value — duplicates have count > 1
            counts = (
                df.group_by(field)
                .agg(pl.len().alias("__count__"))
                .filter(pl.col("__count__") > 1)
            )

            if len(counts) == 0:
                continue

            dup_count = int(counts["__count__"].sum()) - len(counts)  # excess rows
            samples = (
                counts[field].cast(pl.Utf8).drop_nulls().head(5).to_list()
            )
            issues.append(
                QualityIssue(
                    rule_type="duplicate",
                    column=field,
                    description=(
                        f"Field '{field}' has {len(counts)} duplicate value(s) "
                        f"affecting {dup_count} excess row(s)."
                    ),
                    affected_count=dup_count,
                    sample_values=samples,
                    severity="error",
                )
            )

        return issues
