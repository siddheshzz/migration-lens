"""Unit tests for data-quality rules — Phase 2."""

from __future__ import annotations

import polars as pl

from migration_lens.quality.duplicates import DuplicateValueChecker
from migration_lens.quality.encoding import EncodingChecker
from migration_lens.quality.formats import FormatChecker
from migration_lens.quality.nulls import NullChecker
from migration_lens.quality.rules import QualityEngine

# ── NullChecker ──────────────────────────────────────────────────────────────

class TestNullChecker:
    def _df(self) -> pl.DataFrame:
        return pl.DataFrame({
            "Name": ["Alice", None, "Carol", "  ", "Eve"],
            "Email": ["a@x.com", "b@x.com", None, "d@x.com", "e@x.com"],
        })

    def test_detects_null_values(self) -> None:
        df = self._df()
        issues = NullChecker(["Name", "Email"]).check(df)
        null_issues = [i for i in issues if "null" in i.description.lower()]
        assert any(i.column == "Name" for i in null_issues)
        assert any(i.column == "Email" for i in null_issues)

    def test_detects_empty_strings(self) -> None:
        df = pl.DataFrame({"Name": ["Alice", "", "Carol"]})
        issues = NullChecker(["Name"]).check(df)
        assert any("empty" in i.description.lower() for i in issues)

    def test_no_issues_when_all_populated(self) -> None:
        df = pl.DataFrame({"Name": ["Alice", "Bob", "Carol"]})
        issues = NullChecker(["Name"]).check(df)
        assert issues == []

    def test_skips_missing_column(self) -> None:
        df = pl.DataFrame({"Name": ["Alice"]})
        issues = NullChecker(["NonExistent"]).check(df)
        assert issues == []

    def test_whitespace_only_counts_as_empty(self) -> None:
        df = pl.DataFrame({"Name": ["Alice", "   ", "Carol"]})
        issues = NullChecker(["Name"]).check(df)
        assert any("empty" in i.description.lower() for i in issues)


# ── DuplicateValueChecker ─────────────────────────────────────────────────────

class TestDuplicateValueChecker:
    def test_detects_duplicate_emails(self) -> None:
        df = pl.DataFrame({
            "Email": ["a@x.com", "b@x.com", "a@x.com", "c@x.com"],
        })
        issues = DuplicateValueChecker(["Email"]).check(df)
        assert len(issues) == 1
        assert issues[0].column == "Email"
        assert "a@x.com" in issues[0].sample_values

    def test_no_issues_when_all_unique(self) -> None:
        df = pl.DataFrame({"Email": ["a@x.com", "b@x.com", "c@x.com"]})
        issues = DuplicateValueChecker(["Email"]).check(df)
        assert issues == []

    def test_multiple_unique_fields(self) -> None:
        df = pl.DataFrame({
            "Email": ["a@x.com", "a@x.com"],
            "Phone": ["111", "222"],
        })
        issues = DuplicateValueChecker(["Email", "Phone"]).check(df)
        assert any(i.column == "Email" for i in issues)
        assert not any(i.column == "Phone" for i in issues)

    def test_affected_count_correct(self) -> None:
        df = pl.DataFrame({"ID": ["A", "A", "A", "B"]})
        issues = DuplicateValueChecker(["ID"]).check(df)
        assert issues[0].affected_count == 2  # 3 rows total - 1 unique = 2 excess


# ── EncodingChecker ───────────────────────────────────────────────────────────

class TestEncodingChecker:
    def test_detects_bom_marker(self) -> None:
        df = pl.DataFrame({"Name": ["\ufeffAlice", "Bob"]})
        issues = EncodingChecker().check(df)
        assert any("BOM" in i.description for i in issues)

    def test_detects_control_characters(self) -> None:
        df = pl.DataFrame({"Notes": ["good\x01bad", "clean"]})
        issues = EncodingChecker().check(df)
        assert any("non-printable" in i.description.lower() for i in issues)

    def test_clean_unicode_passes(self) -> None:
        """Normal Unicode characters (accents, CJK, etc.) must NOT trigger issues."""
        df = pl.DataFrame({
            "Name": ["Ångström", "José", "张伟", "Ñoño"],
        })
        issues = EncodingChecker().check(df)
        # BOM / control / zero-width checks should all pass
        assert issues == []

    def test_zero_width_space_detected(self) -> None:
        df = pl.DataFrame({"Name": ["Alice\u200bSmith", "Bob"]})
        issues = EncodingChecker().check(df)
        assert any("zero-width" in i.description.lower() or "invisible" in i.description.lower()
                   for i in issues)

    def test_empty_df_no_crash(self) -> None:
        df = pl.DataFrame({"Name": pl.Series([], dtype=pl.Utf8)})
        issues = EncodingChecker().check(df)
        assert issues == []


# ── FormatChecker ─────────────────────────────────────────────────────────────

class TestFormatChecker:
    def test_valid_emails_pass(self) -> None:
        df = pl.DataFrame({"Email": ["alice@example.com", "bob.smith@x.co.uk"]})
        issues = FormatChecker({"Email": {"type": "email"}}).check(df)
        assert issues == []

    def test_invalid_emails_caught(self) -> None:
        df = pl.DataFrame({"Email": ["not-an-email", "missing@", "alice@example.com"]})
        issues = FormatChecker({"Email": {"type": "email"}}).check(df)
        assert len(issues) == 1
        assert issues[0].affected_count == 2

    def test_valid_enum_passes(self) -> None:
        df = pl.DataFrame({"Status": ["Active", "Inactive", "Pending"]})
        rules: dict[str, dict[str, object]] = {
            "Status": {"type": "enum", "values": ["Active", "Inactive", "Pending"]},
        }
        issues = FormatChecker(rules).check(df)
        assert issues == []

    def test_invalid_enum_caught(self) -> None:
        df = pl.DataFrame({"Status": ["Active", "Unknown", "Active"]})
        rules: dict[str, dict[str, object]] = {
            "Status": {"type": "enum", "values": ["Active", "Inactive"]},
        }
        issues = FormatChecker(rules).check(df)
        assert len(issues) == 1
        assert issues[0].affected_count == 1

    def test_date_format_valid(self) -> None:
        df = pl.DataFrame({"DOB": ["1985-04-10", "1990-12-01"]})
        rules: dict[str, dict[str, object]] = {
            "DOB": {"type": "date", "format": "%Y-%m-%d"},
        }
        issues = FormatChecker(rules).check(df)
        assert issues == []

    def test_date_format_invalid(self) -> None:
        df = pl.DataFrame({"DOB": ["1985-04-10", "10/04/1985", "not-a-date"]})
        rules: dict[str, dict[str, object]] = {
            "DOB": {"type": "date", "format": "%Y-%m-%d"},
        }
        issues = FormatChecker(rules).check(df)
        assert len(issues) == 1
        assert issues[0].affected_count == 2

    def test_missing_column_skipped(self) -> None:
        df = pl.DataFrame({"Name": ["Alice"]})
        issues = FormatChecker({"NonExistent": {"type": "email"}}).check(df)
        assert issues == []


# ── QualityEngine ─────────────────────────────────────────────────────────────

class TestQualityEngine:
    def test_full_quality_run_no_issues(self) -> None:
        df = pl.DataFrame({
            "Email": ["alice@example.com", "bob@example.com"],
            "Status": ["Active", "Inactive"],
        })
        engine = QualityEngine(
            required_fields=["Email"],
            unique_fields=["Email"],
            detect_encoding_anomalies=True,
            format_rules={"Email": {"type": "email"}},
        )
        issues = engine.run(df)
        assert issues == []

    def test_full_quality_run_with_issues(self) -> None:
        df = pl.DataFrame({
            "Email": ["not-an-email", None, "alice@example.com"],
            "Status": ["Active", "Active", "Active"],
        })
        engine = QualityEngine(
            required_fields=["Email"],
            unique_fields=["Status"],
            format_rules={"Email": {"type": "email"}},
        )
        issues = engine.run(df)
        # Expect: 1 null issue (Email), 1 format issue (Email), 1 duplicate issue (Status)
        assert len(issues) >= 2
        rule_types = {i.rule_type for i in issues}
        assert "null" in rule_types
        assert "format" in rule_types

    def test_empty_config_no_issues(self) -> None:
        df = pl.DataFrame({"Name": ["Alice", None]})
        issues = QualityEngine().run(df)
        assert issues == []
