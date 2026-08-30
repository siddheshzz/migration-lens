"""Unit tests for all reporting modules — JsonReporter, CsvReporter, ExcelReporter, HtmlReporter."""
from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from migration_lens.models.results import FieldMismatch, ValidationResult, ValidationSummary
from migration_lens.reporting.csv import CsvReporter
from migration_lens.reporting.excel import ExcelReporter
from migration_lens.reporting.html import HtmlReporter
from migration_lens.reporting.json import JsonReporter


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _make_result(passed: bool = True) -> ValidationResult:
    """Build a minimal but realistic ValidationResult for testing."""
    summary = ValidationSummary(
        source_count=5,
        target_count=5,
        matched_count=5,
        missing_count=0,
        extra_count=0,
        duplicate_count_source=0,
        duplicate_count_target=0,
        mismatch_count=0,
        quality_issue_count=0,
        passed=passed,
    )
    return ValidationResult(
        run_id="test-run-001",
        config_name="Test Config",
        summary=summary,
        engine_version="0.1.0",
        started_at=datetime(2024, 1, 1, 0, 0, 0, tzinfo=UTC),
        completed_at=datetime(2024, 1, 1, 0, 0, 5, tzinfo=UTC),
    )


def _make_result_with_issues() -> ValidationResult:
    """Build a ValidationResult with mismatches, missing records, and quality issues."""
    summary = ValidationSummary(
        source_count=10,
        target_count=8,
        matched_count=8,
        missing_count=2,
        extra_count=0,
        duplicate_count_source=0,
        duplicate_count_target=0,
        mismatch_count=1,
        quality_issue_count=1,
        passed=False,
    )
    mismatches = [
        FieldMismatch(
            key="Alice|Smith|1990-01-01|555-0001",
            field="Email",
            source_value="alice@old.com",
            target_value="alice@new.com",
            expected_value="alice@old.com",
            mismatch_type="value_mismatch",
        )
    ]
    missing = [{"FirstName": "Bob", "LastName": "Jones", "DateOfBirth": "1985-05-15"}]
    quality_issues = [
        {
            "rule_type": "null",
            "column": "Email",
            "description": "1 null value(s) in required field 'Email'",
            "affected_count": 1,
            "sample_values": [""],
            "severity": "error",
        }
    ]
    return ValidationResult(
        run_id="test-run-002",
        config_name="Issues Config",
        summary=summary,
        field_mismatches=mismatches,
        missing_records=missing,
        quality_issues=quality_issues,
        engine_version="0.1.0",
        started_at=datetime(2024, 1, 1, 0, 0, 0, tzinfo=UTC),
        completed_at=datetime(2024, 1, 1, 0, 0, 5, tzinfo=UTC),
    )


# ---------------------------------------------------------------------------
# JsonReporter
# ---------------------------------------------------------------------------

class TestJsonReporter:
    def test_write_creates_file(self, tmp_path: Path) -> None:
        result = _make_result()
        out = tmp_path / "report.json"
        returned = JsonReporter(out).write(result)
        assert returned == out
        assert out.exists()

    def test_json_is_valid(self, tmp_path: Path) -> None:
        result = _make_result()
        out = tmp_path / "report.json"
        JsonReporter(out).write(result)
        data = json.loads(out.read_text())
        assert data["run_id"] == "test-run-001"
        assert data["config_name"] == "Test Config"
        assert data["summary"]["source_count"] == 5
        assert data["summary"]["passed"] is True

    def test_creates_parent_dirs(self, tmp_path: Path) -> None:
        out = tmp_path / "nested" / "deep" / "report.json"
        JsonReporter(out).write(_make_result())
        assert out.exists()

    def test_result_with_issues_serialized(self, tmp_path: Path) -> None:
        result = _make_result_with_issues()
        out = tmp_path / "report.json"
        JsonReporter(out).write(result)
        data = json.loads(out.read_text())
        assert data["summary"]["mismatch_count"] == 1
        assert data["summary"]["quality_issue_count"] == 1
        assert len(data["field_mismatches"]) == 1
        assert len(data["quality_issues"]) == 1


# ---------------------------------------------------------------------------
# CsvReporter
# ---------------------------------------------------------------------------

class TestCsvReporter:
    def test_write_creates_summary(self, tmp_path: Path) -> None:
        result = _make_result()
        paths = CsvReporter(tmp_path / "csv_out").write(result)
        names = [p.name for p in paths]
        assert "summary.csv" in names

    def test_summary_csv_content(self, tmp_path: Path) -> None:
        result = _make_result()
        out_dir = tmp_path / "csv_out"
        CsvReporter(out_dir).write(result)
        rows = list(csv.reader((out_dir / "summary.csv").open()))
        assert rows[0] == ["metric", "value"]
        # Check source_count row
        metric_map = {row[0]: row[1] for row in rows[1:]}
        assert metric_map["source_count"] == "5"
        assert metric_map["passed"] == "True"

    def test_no_extra_files_when_empty(self, tmp_path: Path) -> None:
        result = _make_result()
        out_dir = tmp_path / "csv_out"
        paths = CsvReporter(out_dir).write(result)
        names = [p.name for p in paths]
        # Clean result: only summary.csv, no mismatch/missing/quality files
        assert "field_mismatches.csv" not in names
        assert "missing_records.csv" not in names
        assert "quality_issues.csv" not in names

    def test_writes_mismatches_when_present(self, tmp_path: Path) -> None:
        result = _make_result_with_issues()
        out_dir = tmp_path / "csv_out"
        paths = CsvReporter(out_dir).write(result)
        names = [p.name for p in paths]
        assert "field_mismatches.csv" in names
        assert "missing_records.csv" in names
        assert "quality_issues.csv" in names

    def test_mismatch_csv_headers(self, tmp_path: Path) -> None:
        result = _make_result_with_issues()
        out_dir = tmp_path / "csv_out"
        CsvReporter(out_dir).write(result)
        rows = list(csv.reader((out_dir / "field_mismatches.csv").open()))
        assert "key" in rows[0]
        assert "field" in rows[0]
        assert "mismatch_type" in rows[0]
        assert len(rows) == 2  # header + 1 mismatch

    def test_creates_output_dir(self, tmp_path: Path) -> None:
        out_dir = tmp_path / "new" / "dir"
        assert not out_dir.exists()
        CsvReporter(out_dir).write(_make_result())
        assert out_dir.exists()


# ---------------------------------------------------------------------------
# ExcelReporter
# ---------------------------------------------------------------------------

class TestExcelReporter:
    def test_write_creates_xlsx(self, tmp_path: Path) -> None:
        out = tmp_path / "report.xlsx"
        returned = ExcelReporter(out).write(_make_result())
        assert returned == out
        assert out.exists()
        assert out.stat().st_size > 0

    def test_xlsx_has_expected_sheets(self, tmp_path: Path) -> None:
        from openpyxl import load_workbook

        out = tmp_path / "report.xlsx"
        ExcelReporter(out).write(_make_result())
        wb = load_workbook(out)
        assert "Summary" in wb.sheetnames
        assert "Field Mismatches" in wb.sheetnames
        assert "Data Quality Issues" in wb.sheetnames
        assert "Missing Records" in wb.sheetnames
        assert "Extra Records" in wb.sheetnames

    def test_summary_sheet_has_run_id(self, tmp_path: Path) -> None:
        from openpyxl import load_workbook

        out = tmp_path / "report.xlsx"
        ExcelReporter(out).write(_make_result())
        wb = load_workbook(out)
        ws = wb["Summary"]
        all_values = [str(cell.value or "") for row in ws.iter_rows() for cell in row]
        assert "test-run-001" in all_values

    def test_xlsx_with_issues(self, tmp_path: Path) -> None:
        from openpyxl import load_workbook

        out = tmp_path / "report.xlsx"
        ExcelReporter(out).write(_make_result_with_issues())
        wb = load_workbook(out)
        # Field Mismatches sheet should have header + 1 data row
        ws = wb["Field Mismatches"]
        rows = list(ws.iter_rows(values_only=True))
        assert len(rows) >= 2

    def test_creates_parent_dirs(self, tmp_path: Path) -> None:
        out = tmp_path / "nested" / "report.xlsx"
        ExcelReporter(out).write(_make_result())
        assert out.exists()


# ---------------------------------------------------------------------------
# HtmlReporter
# ---------------------------------------------------------------------------

class TestHtmlReporter:
    def test_write_creates_html(self, tmp_path: Path) -> None:
        out = tmp_path / "report.html"
        returned = HtmlReporter(out).write(_make_result())
        assert returned == out
        assert out.exists()

    def test_html_contains_run_id(self, tmp_path: Path) -> None:
        out = tmp_path / "report.html"
        HtmlReporter(out).write(_make_result())
        content = out.read_text(encoding="utf-8")
        assert "test-run-001" in content

    def test_html_contains_pass_badge(self, tmp_path: Path) -> None:
        out = tmp_path / "report.html"
        HtmlReporter(out).write(_make_result(passed=True))
        content = out.read_text(encoding="utf-8")
        assert "PASS" in content

    def test_html_contains_fail_badge(self, tmp_path: Path) -> None:
        out = tmp_path / "report.html"
        HtmlReporter(out).write(_make_result(passed=False))
        content = out.read_text(encoding="utf-8")
        assert "FAIL" in content

    def test_html_contains_summary_counts(self, tmp_path: Path) -> None:
        out = tmp_path / "report.html"
        HtmlReporter(out).write(_make_result())
        content = out.read_text(encoding="utf-8")
        assert "Source Records" in content
        assert "Target Records" in content
        assert "Field Mismatches" in content

    def test_html_with_issues_shows_table(self, tmp_path: Path) -> None:
        out = tmp_path / "report.html"
        HtmlReporter(out).write(_make_result_with_issues())
        content = out.read_text(encoding="utf-8")
        assert "alice@old.com" in content
        assert "Email" in content
        assert "null" in content  # quality issue rule_type

    def test_creates_parent_dirs(self, tmp_path: Path) -> None:
        out = tmp_path / "nested" / "report.html"
        HtmlReporter(out).write(_make_result())
        assert out.exists()

    def test_html_is_valid_document(self, tmp_path: Path) -> None:
        out = tmp_path / "report.html"
        HtmlReporter(out).write(_make_result())
        content = out.read_text(encoding="utf-8")
        assert content.startswith("<!DOCTYPE html>")
        assert "</html>" in content
