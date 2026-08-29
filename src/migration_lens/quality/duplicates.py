"""
DuplicateValueChecker — detects non-unique values in columns that must be unique.

Unlike the Matcher's ``DuplicateDetector`` (which checks composite keys),
this checker validates data-quality uniqueness constraints defined in YAML,
e.g. ``unique: true`` on an email column.
"""

from __future__ import annotations

import polars as pl

from migration_lens.quality.rules import QualityIssue


class DuplicateValueChecker:
    """Check that specified columns contain only unique values.

    Parameters
    ----------
    unique_columns:
        List of column names that must contain unique values.
    """

    def __init__(self, unique_columns: list[str]) -> None:
        self.unique_columns = unique_columns

    def check(self, df: pl.DataFrame) -> list[QualityIssue]:
        """Find columns with duplicate values.

        Parameters
        ----------
        df:
            DataFrame to inspect.

        Returns
        -------
        list[QualityIssue]
            One issue per column that contains duplicate values.
        """
        raise NotImplementedError(
            "DuplicateValueChecker.check() — implemented in Phase 2"
        )
