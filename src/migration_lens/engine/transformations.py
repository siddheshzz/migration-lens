"""
TransformationEngine — applies YAML-defined value transformations to source data.

Transformations normalize source values before comparison so that legitimate
format differences (e.g. ``"TRUE"`` → ``True``, date format changes) do not
cause false mismatches.

All transformations are vectorized Polars expressions.
"""

from __future__ import annotations

import re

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
        result = series.cast(pl.Utf8)
        for rule in self.rules:
            rule_type = str(rule.get("type", ""))
            params = rule.get("params", {})
            if not isinstance(params, dict):
                params = {}

            strict = bool(rule.get("strict", False))

            if rule_type == "value_map":
                mapping = {str(k): str(v) for k, v in params.items()}
                result = self.apply_value_map(result, mapping, strict=strict)
            elif rule_type == "date_format":
                from_fmt = str(params.get("from_format", "%Y-%m-%d"))
                to_fmt = str(params.get("to_format", "%Y-%m-%d"))
                converted = self.apply_date_format(result, from_fmt, to_fmt)
                # Non-strict: keep the original text when it can't be parsed so
                # the failure is visible as a mismatch rather than a silent null.
                result = converted if strict else converted.fill_null(result)
            elif rule_type == "boolean_map":
                true_vals = [str(v) for v in (params.get("true_values") or ["true", "1", "yes", "y"])]
                false_vals = [str(v) for v in (params.get("false_values") or ["false", "0", "no", "n"])]
                result = self.apply_boolean_map(result, true_vals, false_vals)
            elif rule_type == "trim":
                result = result.str.strip_chars()
            elif rule_type == "lowercase":
                result = result.str.to_lowercase()
            elif rule_type == "uppercase":
                result = result.str.to_uppercase()
            elif rule_type == "regex_replace":
                pattern = str(params.get("pattern", ""))
                replacement = str(params.get("replacement", ""))
                result = result.str.replace_all(pattern, replacement)

        return result

    def apply_value_map(
        self, series: pl.Series, mapping: dict[str, str], strict: bool = False
    ) -> pl.Series:
        """Replace values using a static lookup map.

        Parameters
        ----------
        series:
            Input Series.
        mapping:
            Dict of ``{source_value: target_value}`` pairs.

        strict:
            If ``True``, unmapped non-null values become null (reported later
            as ``transform_failed``) instead of passing through.

        Returns
        -------
        pl.Series
            Series with mapped values; unmapped values pass through unchanged
            unless *strict*.
        """
        if not mapping:
            return series

        # Build a when/then/otherwise chain — vectorized, no row iteration
        str_series = series.cast(pl.Utf8)
        expr: pl.Expr = (
            pl.lit(None, dtype=pl.Utf8) if strict else pl.lit(str_series).cast(pl.Utf8)
        )
        for src_val, tgt_val in reversed(list(mapping.items())):
            expr = (
                pl.when(pl.lit(str_series) == pl.lit(src_val))
                .then(pl.lit(tgt_val))
                .otherwise(expr)
            )

        # Evaluate the expression via a temporary single-column DataFrame
        return pl.DataFrame({"__val__": str_series}).select(expr.alias("__val__"))["__val__"]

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
        return (
            series.cast(pl.Utf8)
            .str.to_date(format=from_format, strict=False)
            .dt.strftime(to_format)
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
        lowered = series.cast(pl.Utf8).str.to_lowercase()
        true_lower = [v.lower() for v in true_values]
        false_lower = [v.lower() for v in false_values]

        # Build mapping dict: true_value → "true", false_value → "false"
        mapping = {v: "true" for v in true_lower}
        mapping.update({v: "false" for v in false_lower})

        # replace_strict returns null for unmapped values — fill with original lowercased
        return lowered.replace_strict(mapping, default=None).fill_null(lowered)


# Suppress unused import — re is used indirectly via regex_replace
_re = re
