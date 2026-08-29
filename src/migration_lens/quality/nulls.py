"""
NullChecker — detects null, empty, and whitespace-only values.

Null checks run on the target dataset. Each column can be configured with:
- ``not_null: true`` — fails if any null/None values exist.
- ``not_empty: true`` — fails if any empty string values exist.
- ``not_blank: true`` — fails if any whitespace-only string values exist.
"""

from __future__ import annotations

import polars as pl

from migration_lens.quality.rules import QualityIssue


class NullChecker:
    """Check for null, empty, and blank values in configured columns.

    Parameters
    ----------
    column_rules:
        Dict mapping column name → null-check config dict. Example::

            {"email": {"not_null": True, "not_empty": True}}
    """

    def __init__(self, column_rules: dict[str, dict[str, bool]]) -> None:
        self.column_rules = column_rules

    def check(self, df: pl.DataFrame) -> list[QualityIssue]:
        """Run null/empty/blank checks on *df*.

        Parameters
        ----------
        df:
            DataFrame to inspect.

        Returns
        -------
        list[QualityIssue]
            One issue per column/rule combination that fails.
        """
        raise NotImplementedError("NullChecker.check() — implemented in Phase 2")
