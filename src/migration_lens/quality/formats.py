"""
FormatChecker — validates field values against expected formats.

Supported format types (configured in YAML):
- ``date``: validates date string format (e.g. ``%Y-%m-%d``).
- ``email``: basic RFC 5322 pattern check.
- ``phone``: configurable regex pattern.
- ``enum``: value must be in a configured allowed-values list.
- ``regex``: arbitrary regular expression.

All checks use Polars string operations — no row iteration.
"""

from __future__ import annotations

import polars as pl

from migration_lens.quality.rules import QualityIssue


class FormatChecker:
    """Validate column values against configured format rules.

    Parameters
    ----------
    format_rules:
        List of format rule dicts from YAML. Each must have ``column``,
        ``format_type``, and format-specific parameters.
    """

    def __init__(self, format_rules: list[dict[str, object]]) -> None:
        self.format_rules = format_rules

    def check(self, df: pl.DataFrame) -> list[QualityIssue]:
        """Run all format rules against *df*.

        Parameters
        ----------
        df:
            DataFrame to inspect.

        Returns
        -------
        list[QualityIssue]
            Issues with ``rule_type="format"``.
        """
        raise NotImplementedError("FormatChecker.check() — implemented in Phase 2")

    def check_date_format(
        self, series: pl.Series, date_format: str
    ) -> pl.Series:
        """Return boolean Series: True where value matches *date_format*.

        Parameters
        ----------
        series:
            Input string Series.
        date_format:
            ``strftime``-style format string.

        Returns
        -------
        pl.Series
            Boolean mask (True = valid format).
        """
        raise NotImplementedError(
            "FormatChecker.check_date_format() — implemented in Phase 2"
        )

    def check_email_format(self, series: pl.Series) -> pl.Series:
        """Return boolean Series: True where value looks like a valid email.

        Parameters
        ----------
        series:
            Input string Series.

        Returns
        -------
        pl.Series
            Boolean mask (True = valid email).
        """
        raise NotImplementedError(
            "FormatChecker.check_email_format() — implemented in Phase 2"
        )
