"""
TransformationEngine — applies YAML-defined value transformations to source data.

Transformations normalize source values before comparison so that legitimate
format differences (e.g. ``"TRUE"`` → ``True``, date format changes) do not
cause false mismatches.

All transformations are vectorized Polars expressions.
"""

from __future__ import annotations

import polars as pl


class TransformationEngine:
    """Apply a list of transformation rules to a Polars DataFrame column.

    Parameters
    ----------
    rules:
        List of transformation rule dicts. Each rule must have a ``type`` key
        and type-specific parameters (e.g. ``value_map``, ``regex``, ``format``).
    """

    def __init__(self, rules: list[dict[str, object]]) -> None:
        self.rules = rules

    def apply(self, series: pl.Series) -> pl.Series:
        """Apply all configured rules to *series* in order.

        Parameters
        ----------
        series:
            Input Polars Series (source column values).

        Returns
        -------
        pl.Series
            Transformed Series with the same index alignment as *series*.
        """
        raise NotImplementedError(
            "TransformationEngine.apply() — implemented in Phase 1"
        )

    def apply_value_map(
        self, series: pl.Series, mapping: dict[str, str]
    ) -> pl.Series:
        """Replace values using a static lookup map.

        Parameters
        ----------
        series:
            Input Series.
        mapping:
            Dict of ``{source_value: target_value}`` pairs.

        Returns
        -------
        pl.Series
            Series with mapped values; unmapped values pass through unchanged.
        """
        raise NotImplementedError(
            "TransformationEngine.apply_value_map() — implemented in Phase 1"
        )

    def apply_date_format(
        self, series: pl.Series, from_format: str, to_format: str
    ) -> pl.Series:
        """Reformat date strings from *from_format* to *to_format*.

        Parameters
        ----------
        series:
            Input Series containing date strings.
        from_format:
            ``strftime``-style format of the input values.
        to_format:
            ``strftime``-style format to produce.

        Returns
        -------
        pl.Series
            Series with reformatted date strings.
        """
        raise NotImplementedError(
            "TransformationEngine.apply_date_format() — implemented in Phase 1"
        )

    def apply_boolean_map(
        self, series: pl.Series, true_values: list[str], false_values: list[str]
    ) -> pl.Series:
        """Normalize boolean representations to ``"true"``/``"false"`` strings.

        Parameters
        ----------
        series:
            Input Series.
        true_values:
            Values to treat as ``True`` (e.g. ``["1", "yes", "Y", "TRUE"]``).
        false_values:
            Values to treat as ``False`` (e.g. ``["0", "no", "N", "FALSE"]``).

        Returns
        -------
        pl.Series
            Normalized boolean string Series.
        """
        raise NotImplementedError(
            "TransformationEngine.apply_boolean_map() — implemented in Phase 1"
        )
