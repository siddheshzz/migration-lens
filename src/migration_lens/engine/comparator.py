"""
Comparator — field-level comparison between matched source and target records.

After the Reconciler produces matched pairs (joined on ``__key__``), the
Comparator inspects each mapped field, applies any configured transformation
rules to the source value, then checks equality.

All operations are vectorized Polars expressions — no row-by-row Python loops.
"""

from __future__ import annotations

import polars as pl


class Comparator:
    """Compare source and target field values for matched record pairs.

    Parameters
    ----------
    field_mappings:
        List of field mapping configurations. Each entry specifies the source
        column name, target column name, and optional transformation rules.
    case_sensitive:
        If ``False``, string comparisons are case-insensitive. Default ``True``.
    ignore_whitespace:
        If ``True``, strip whitespace before comparing. Default ``True``.
    """

    def __init__(
        self,
        field_mappings: list[dict[str, object]],
        case_sensitive: bool = True,
        ignore_whitespace: bool = True,
    ) -> None:
        self.field_mappings = field_mappings
        self.case_sensitive = case_sensitive
        self.ignore_whitespace = ignore_whitespace

    def compare(self, matched_df: pl.DataFrame) -> pl.DataFrame:
        """Compare all mapped fields and return a mismatch DataFrame.

        Parameters
        ----------
        matched_df:
            DataFrame produced by the Reconciler's ``join`` step. Contains
            both source (``_source`` suffix) and target columns.

        Returns
        -------
        pl.DataFrame
            One row per field mismatch with columns:
            ``__key__``, ``field``, ``source_value``, ``target_value``,
            ``expected_value`` (post-transformation), ``mismatch_type``.
        """
        raise NotImplementedError("Comparator.compare() — implemented in Phase 1")

    def compare_field(
        self,
        df: pl.DataFrame,
        source_col: str,
        target_col: str,
    ) -> pl.Series:
        """Return a boolean Series: ``True`` where source and target values match.

        Parameters
        ----------
        df:
            Matched DataFrame.
        source_col:
            Source column name (after transformation).
        target_col:
            Target column name.

        Returns
        -------
        pl.Series
            Boolean Series aligned with *df* rows.
        """
        raise NotImplementedError("Comparator.compare_field() — implemented in Phase 1")
