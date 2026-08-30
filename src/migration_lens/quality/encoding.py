"""
EncodingChecker — detects Unicode anomalies and control characters.

Checks for BOM markers, non-printable characters, and zero-width spaces.
Uses Polars str.contains() with regex patterns — no row iteration.
"""

from __future__ import annotations

import polars as pl

from migration_lens.quality.rules import QualityIssue

# Control characters: ASCII 0–8 and 11–31 (exclude tab=9, LF=10, CR=13)
_CONTROL_CHAR_PATTERN = r"[\x00-\x08\x0b\x0c\x0e-\x1f]"
_BOM_PATTERN = r"\ufeff"
_ZERO_WIDTH_PATTERN = r"[\u200b\u200c\u200d\ufeff]"


class EncodingChecker:
    """Detect encoding anomalies and control characters in all string columns.

    Checks applied to every string column in the DataFrame unless excluded.
    """

    def check(self, df: pl.DataFrame) -> list[QualityIssue]:
        """Scan all string columns for encoding anomalies.

        Parameters
        ----------
        df:
            DataFrame to inspect.

        Returns
        -------
        list[QualityIssue]
            Issues with rule_type ``"encoding"``.
        """
        issues: list[QualityIssue] = []
        string_cols = [
            col for col in df.columns
            if df[col].dtype in (pl.Utf8, pl.String)
        ]

        for col_name in string_cols:
            col = df[col_name].drop_nulls()
            if len(col) == 0:
                continue

            # BOM marker check
            bom_mask = col.str.contains(_BOM_PATTERN, literal=False)
            bom_count = int(bom_mask.sum())
            if bom_count > 0:
                samples = col.filter(bom_mask).head(5).to_list()
                issues.append(QualityIssue(
                    rule_type="encoding",
                    column=col_name,
                    description=f"Column '{col_name}' contains {bom_count} BOM marker(s).",
                    affected_count=bom_count,
                    sample_values=[repr(s) for s in samples],
                    severity="warning",
                ))

            # Control character check
            ctrl_mask = col.str.contains(_CONTROL_CHAR_PATTERN, literal=False)
            ctrl_count = int(ctrl_mask.sum())
            if ctrl_count > 0:
                samples = col.filter(ctrl_mask).head(5).to_list()
                issues.append(QualityIssue(
                    rule_type="encoding",
                    column=col_name,
                    description=(
                        f"Column '{col_name}' contains {ctrl_count} non-printable "
                        "control character(s)."
                    ),
                    affected_count=ctrl_count,
                    sample_values=[repr(s) for s in samples],
                    severity="warning",
                ))

            # Zero-width space check
            zw_mask = col.str.contains(_ZERO_WIDTH_PATTERN, literal=False)
            zw_count = int(zw_mask.sum())
            if zw_count > 0:
                samples = col.filter(zw_mask).head(5).to_list()
                issues.append(QualityIssue(
                    rule_type="encoding",
                    column=col_name,
                    description=(
                        f"Column '{col_name}' contains {zw_count} zero-width "
                        "or invisible character(s)."
                    ),
                    affected_count=zw_count,
                    sample_values=[repr(s) for s in samples],
                    severity="warning",
                ))

        return issues
