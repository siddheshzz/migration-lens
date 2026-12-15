"""
Comparator — field-level comparison between matched source and target records.

After the Reconciler produces matched pairs (joined on ``__key__``), the
Comparator inspects each mapped field, applies any configured transformation
rules to the source value, then checks equality.

All operations are vectorized Polars expressions — no row-by-row Python loops.
"""

from __future__ import annotations

from typing import Any

import polars as pl

from migration_lens.engine.transformations import TransformationEngine
from migration_lens.models.results import FieldMismatch


class Comparator:
    """Compare source and target field values for matched record pairs.

    Parameters
    ----------
    field_mappings:
        List of field mapping configurations. Each entry is a dict (or
        :class:`~migration_lens.models.config.FieldMapping`) with keys:
        ``source``, ``target``, ``transformations``, ``ignore_case``,
        ``ignore_whitespace``.
    case_sensitive:
        Global default for string comparisons. Per-field ``ignore_case``
        overrides this. Default ``True``.
    ignore_whitespace:
        Global default for whitespace stripping before compare. Default ``True``.
    """

    def __init__(
        self,
        field_mappings: list[dict[str, Any]],
        case_sensitive: bool = True,
        ignore_whitespace: bool = True,
    ) -> None:
        self.field_mappings = field_mappings
        self.case_sensitive = case_sensitive
        self.ignore_whitespace = ignore_whitespace

    def compare(self, matched_df: pl.DataFrame) -> list[FieldMismatch]:
        """Compare all mapped fields and return a list of mismatches.

        Parameters
        ----------
        matched_df:
            DataFrame produced by the Reconciler's inner join. Contains both
            source and target columns; target columns have ``_target`` suffix.

        Returns
        -------
        list[FieldMismatch]
            One entry per field mismatch across all matched records.
        """
        mismatches: list[FieldMismatch] = []

        for mapping in self.field_mappings:
            src_col = str(mapping.get("source", ""))
            tgt_col = str(mapping.get("target", ""))
            transformations = mapping.get("transformations", [])
            ignore_case = bool(mapping.get("ignore_case", not self.case_sensitive))
            ignore_ws = bool(mapping.get("ignore_whitespace", self.ignore_whitespace))

            if not isinstance(transformations, list):
                transformations = []

            # Determine actual column names in the joined DataFrame.
            # Source column keeps original name; target column gets _target suffix
            # if it collides with source, otherwise keeps original name.
            actual_src_col = src_col
            # The reconciler joins with suffix="_target" on non-key columns
            # When src and tgt have the same column name, the target gets suffixed.
            if tgt_col == src_col:
                actual_tgt_col = f"{tgt_col}_target"
            else:
                actual_tgt_col = tgt_col if tgt_col in matched_df.columns else f"{tgt_col}_target"

            if actual_src_col not in matched_df.columns:
                continue
            if actual_tgt_col not in matched_df.columns:
                # Try without suffix
                if tgt_col in matched_df.columns:
                    actual_tgt_col = tgt_col
                else:
                    continue

            # Apply transformations to source column
            src_series = matched_df[actual_src_col]
            if transformations:
                rules: list[dict[str, object]] = []
                for t in transformations:
                    if hasattr(t, "type"):
                        # Pydantic TransformationRule object
                        rules.append({"type": str(t.type), "params": dict(t.params)})  # type: ignore[union-attr]
                    elif isinstance(t, dict):
                        rules.append(t)
                engine = TransformationEngine(rules)
                expected_series = engine.apply(src_series)
            else:
                expected_series = src_series.cast(pl.Utf8)

            tgt_series = matched_df[actual_tgt_col].cast(pl.Utf8)

            # Normalize for comparison
            cmp_expected = expected_series.cast(pl.Utf8)
            cmp_target = tgt_series

            if ignore_ws:
                cmp_expected = cmp_expected.str.strip_chars()
                cmp_target = cmp_target.str.strip_chars()

            if ignore_case:
                cmp_expected = cmp_expected.str.to_lowercase()
                cmp_target = cmp_target.str.to_lowercase()

            # A transformation that turned a real source value into null failed
            # (unmapped picklist value, unparseable date in strict mode).
            transform_failed = src_series.is_not_null() & expected_series.is_null()

            # Vectorized normalized equality check
            match_mask = (
                (cmp_expected == cmp_target).fill_null(False)
                | (cmp_expected.is_null() & cmp_target.is_null())
            ) & ~transform_failed

            # Collect mismatch rows
            keys = matched_df["__key__"]
            raw_src = src_series.cast(pl.Utf8)

            mismatch_indices = (~match_mask).arg_true()
            for idx in mismatch_indices.to_list():
                key_val = str(keys[idx])
                src_val = raw_src[idx]
                tgt_val = tgt_series[idx]
                exp_val = expected_series[idx]

                # Determine mismatch type
                if transform_failed[idx]:
                    mismatch_type = "transform_failed"
                elif src_val is None or tgt_val is None:
                    mismatch_type = "null_mismatch"
                else:
                    mismatch_type = "value_mismatch"

                mismatches.append(
                    FieldMismatch(
                        key=key_val,
                        field=tgt_col,
                        source_value=str(src_val) if src_val is not None else None,
                        target_value=str(tgt_val) if tgt_val is not None else None,
                        expected_value=str(exp_val) if exp_val is not None else None,
                        mismatch_type=mismatch_type,
                    )
                )

        return mismatches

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
            Source column name (before transformation).
        target_col:
            Target column name.

        Returns
        -------
        pl.Series
            Boolean Series aligned with *df* rows.
        """
        src = df[source_col].cast(pl.Utf8)
        tgt = df[target_col].cast(pl.Utf8)

        if self.ignore_whitespace:
            src = src.str.strip_chars()
            tgt = tgt.str.strip_chars()

        if not self.case_sensitive:
            src = src.str.to_lowercase()
            tgt = tgt.str.to_lowercase()

        return (src == tgt) | (src.is_null() & tgt.is_null())
