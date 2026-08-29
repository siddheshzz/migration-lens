"""
EncodingChecker — detects encoding anomalies in string columns.

Checks for: non-printable characters, UTF-8 BOM markers, mojibake (garbled
multi-byte sequences), and control characters (except tab/newline).

All operations use Polars string expressions — no row iteration.
"""

from __future__ import annotations

import polars as pl

from migration_lens.quality.rules import QualityIssue


class EncodingChecker:
    """Detect encoding anomalies in string columns.

    Parameters
    ----------
    columns:
        List of string column names to inspect. Pass an empty list to skip.
    """

    def __init__(self, columns: list[str]) -> None:
        self.columns = columns

    def check(self, df: pl.DataFrame) -> list[QualityIssue]:
        """Scan string columns for encoding issues.

        Parameters
        ----------
        df:
            DataFrame to inspect.

        Returns
        -------
        list[QualityIssue]
            Issues with ``rule_type="encoding"``.
        """
        raise NotImplementedError("EncodingChecker.check() — implemented in Phase 2")

    def has_non_printable(self, series: pl.Series) -> pl.Series:
        """Return boolean Series: True where value contains non-printable chars.

        Parameters
        ----------
        series:
            Input string Series.

        Returns
        -------
        pl.Series
            Boolean mask.
        """
        raise NotImplementedError(
            "EncodingChecker.has_non_printable() — implemented in Phase 2"
        )
