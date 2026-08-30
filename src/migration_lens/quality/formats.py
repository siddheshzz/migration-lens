"""
FormatChecker — validates field values against expected formats.

Supported types: email, phone, date, enum, regex.
All checks use Polars string operations — no row iteration.
"""

from __future__ import annotations

import polars as pl

from migration_lens.quality.rules import QualityIssue

_EMAIL_PATTERN = r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
_PHONE_PATTERN = r"^[+]?[0-9\s\-()]{7,15}$"


class FormatChecker:
    """Validate column values against configured format rules.

    Parameters
    ----------
    format_rules:
        Dict mapping column name → format config dict.
        Each config must have ``type`` and optional type-specific keys.

    Example format_rules::

        {
            "Email": {"type": "email"},
            "Phone": {"type": "phone"},
            "DOB":   {"type": "date", "format": "%Y-%m-%d"},
            "Status":{"type": "enum", "values": ["Active", "Inactive"]},
        }
    """

    def __init__(self, format_rules: dict[str, dict[str, object]]) -> None:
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
            Issues with rule_type ``"format"``.
        """
        issues: list[QualityIssue] = []
        for col_name, rule in self.format_rules.items():
            if col_name not in df.columns:
                continue
            col = df[col_name].drop_nulls()
            if len(col) == 0:
                continue

            fmt_type = str(rule.get("type", ""))

            if fmt_type == "email":
                issues.extend(self._check_pattern(
                    col, col_name, _EMAIL_PATTERN,
                    issue_label="invalid_email",
                    desc_template="Column '{col}' has {n} invalid email address(es).",
                ))

            elif fmt_type == "phone":
                pattern = str(rule.get("pattern", _PHONE_PATTERN))
                issues.extend(self._check_pattern(
                    col, col_name, pattern,
                    issue_label="invalid_phone",
                    desc_template="Column '{col}' has {n} invalid phone number(s).",
                ))

            elif fmt_type == "date":
                date_format = str(rule.get("format", "%Y-%m-%d"))
                invalid_mask = self.check_date_format(col, date_format).not_()
                n = int(invalid_mask.sum())
                if n > 0:
                    samples = col.filter(invalid_mask).cast(pl.Utf8).head(5).to_list()
                    issues.append(QualityIssue(
                        rule_type="format",
                        column=col_name,
                        description=f"Column '{col_name}' has {n} invalid date(s) for format '{date_format}'.",
                        affected_count=n,
                        sample_values=samples,
                        severity="error",
                    ))

            elif fmt_type == "enum":
                allowed = [str(v) for v in rule.get("values", [])]  # type: ignore[union-attr]
                invalid_mask = ~col.cast(pl.Utf8).is_in(allowed)
                n = int(invalid_mask.sum())
                if n > 0:
                    samples = col.cast(pl.Utf8).filter(invalid_mask).head(5).to_list()
                    issues.append(QualityIssue(
                        rule_type="format",
                        column=col_name,
                        description=(
                            f"Column '{col_name}' has {n} value(s) not in allowed list: "
                            f"{allowed[:5]}."
                        ),
                        affected_count=n,
                        sample_values=samples,
                        severity="error",
                    ))

            elif fmt_type == "regex":
                pattern = str(rule.get("pattern", ""))
                if pattern:
                    issues.extend(self._check_pattern(
                        col, col_name, pattern,
                        issue_label="invalid_format",
                        desc_template="Column '{col}' has {n} value(s) not matching pattern.",
                    ))

        return issues

    def check_date_format(self, series: pl.Series, date_format: str) -> pl.Series:
        """Return boolean mask: True where value matches *date_format*.

        Parameters
        ----------
        series:
            Input string or date Series.
        date_format:
            strftime-style format string.

        Returns
        -------
        pl.Series
            Boolean mask (True = valid).
        """
        str_series = series.cast(pl.Utf8)
        parsed = str_series.str.to_date(format=date_format, strict=False)
        return parsed.is_not_null()

    def check_email_format(self, series: pl.Series) -> pl.Series:
        """Return boolean mask: True where value looks like a valid email.

        Parameters
        ----------
        series:
            Input string Series.

        Returns
        -------
        pl.Series
            Boolean mask (True = valid email).
        """
        return series.cast(pl.Utf8).str.contains(_EMAIL_PATTERN, literal=False)

    @staticmethod
    def _check_pattern(
        col: pl.Series,
        col_name: str,
        pattern: str,
        issue_label: str,
        desc_template: str,
    ) -> list[QualityIssue]:
        """Return issue list for values NOT matching *pattern*."""
        valid_mask = col.cast(pl.Utf8).str.contains(pattern, literal=False)
        invalid_mask = valid_mask.not_()
        n = int(invalid_mask.sum())
        if n == 0:
            return []
        samples = col.cast(pl.Utf8).filter(invalid_mask).head(5).to_list()
        return [QualityIssue(
            rule_type="format",
            column=col_name,
            description=desc_template.format(col=col_name, n=n),
            affected_count=n,
            sample_values=samples,
            severity="error",
        )]
