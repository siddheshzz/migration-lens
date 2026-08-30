"""
ExcelReporter — writes validation results to a multi-sheet Excel workbook.

Uses ``openpyxl`` to produce a workbook with named sheets:
  - Summary
  - Missing Records
  - Extra Records
  - Duplicate Keys (Source)
  - Duplicate Keys (Target)
  - Field Mismatches
  - Data Quality Issues

XLSX is an output format only — it is never used as internal data storage.
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from migration_lens.models.results import ValidationResult

# Header styling
_HEADER_FONT = Font(bold=True, color="FFFFFF")
_PASS_FILL = PatternFill(fill_type="solid", fgColor="166534")
_FAIL_FILL = PatternFill(fill_type="solid", fgColor="991B1B")
_HEADER_FILL = PatternFill(fill_type="solid", fgColor="1F4E79")


class ExcelReporter:
    """Write a :class:`~migration_lens.models.results.ValidationResult` to a multi-sheet Excel workbook.

    Parameters
    ----------
    output_path:
        Destination ``.xlsx`` file path.
    """

    def __init__(self, output_path: str | Path) -> None:
        self.output_path = Path(output_path)

    def write(self, result: ValidationResult) -> Path:
        """Serialize *result* to an Excel workbook with named sheets.

        Parameters
        ----------
        result:
            A :class:`~migration_lens.models.results.ValidationResult` instance.

        Returns
        -------
        Path
            Path to the written ``.xlsx`` file.
        """
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        wb = Workbook()
        wb.remove(wb.active)  # type: ignore[arg-type]

        self._write_summary_sheet(wb, result)
        self._write_dict_sheet(wb, "Missing Records", result.missing_records)
        self._write_dict_sheet(wb, "Extra Records", result.extra_records)
        self._write_dict_sheet(wb, "Duplicate Keys (Source)", result.duplicate_keys_source)
        self._write_dict_sheet(wb, "Duplicate Keys (Target)", result.duplicate_keys_target)
        self._write_mismatches_sheet(wb, result)
        self._write_quality_sheet(wb, result)

        wb.save(self.output_path)
        return self.output_path

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _write_summary_sheet(self, wb: Workbook, result: ValidationResult) -> None:
        ws = wb.create_sheet("Summary")
        summary = result.summary

        status = "PASS" if summary.passed else "FAIL"
        status_fill = _PASS_FILL if summary.passed else _FAIL_FILL

        # Title row
        ws.append(["Migration Lens — Validation Report"])
        ws["A1"].font = Font(bold=True, size=14)

        ws.append([""])
        ws.append(["Run ID", result.run_id])
        ws.append(["Config", result.config_name])
        ws.append(["Engine Version", result.engine_version])
        ws.append(["Started", str(result.started_at)])
        ws.append(["Completed", str(result.completed_at)])
        ws.append([""])

        # Status row
        ws.append(["Status", status])
        status_cell = ws.cell(row=ws.max_row, column=2)
        status_cell.font = Font(bold=True, color="FFFFFF")
        status_cell.fill = status_fill

        ws.append([""])

        # Metrics header
        metrics_header_row = ws.max_row + 1
        ws.append(["Metric", "Count"])
        for col in range(1, 3):
            cell = ws.cell(row=metrics_header_row, column=col)
            cell.font = _HEADER_FONT
            cell.fill = _HEADER_FILL

        metrics = [
            ("Source Records", summary.source_count),
            ("Target Records", summary.target_count),
            ("Matched Records", summary.matched_count),
            ("Missing in Target", summary.missing_count),
            ("Extra in Target", summary.extra_count),
            ("Duplicate Keys (Source)", summary.duplicate_count_source),
            ("Duplicate Keys (Target)", summary.duplicate_count_target),
            ("Field Mismatches", summary.mismatch_count),
            ("Quality Issues", summary.quality_issue_count),
        ]
        for label, value in metrics:
            ws.append([label, value])

        ws.column_dimensions["A"].width = 30
        ws.column_dimensions["B"].width = 20

    def _write_mismatches_sheet(self, wb: Workbook, result: ValidationResult) -> None:
        ws = wb.create_sheet("Field Mismatches")
        if not result.field_mismatches:
            ws.append(["No field mismatches."])
            return
        headers = ["key", "field", "source_value", "target_value", "expected_value", "mismatch_type"]
        self._write_headers(ws, headers)
        for m in result.field_mismatches:
            ws.append([m.key, m.field, m.source_value, m.target_value, m.expected_value, m.mismatch_type])
        self._autofit(ws)

    def _write_quality_sheet(self, wb: Workbook, result: ValidationResult) -> None:
        ws = wb.create_sheet("Data Quality Issues")
        if not result.quality_issues:
            ws.append(["No quality issues."])
            return
        headers = ["column", "rule_type", "description", "affected_count", "severity", "sample_values"]
        self._write_headers(ws, headers)
        for issue in result.quality_issues:
            ws.append([
                issue.get("column", ""),
                issue.get("rule_type", ""),
                issue.get("description", ""),
                issue.get("affected_count", 0),
                issue.get("severity", ""),
                ", ".join(str(v) for v in issue.get("sample_values", [])),
            ])
        self._autofit(ws)

    def _write_dict_sheet(
        self, wb: Workbook, sheet_name: str, rows: list[dict[str, object]]
    ) -> None:
        ws = wb.create_sheet(sheet_name)
        if not rows:
            ws.append([f"No {sheet_name.lower()}."])
            return
        headers = list(rows[0].keys())
        self._write_headers(ws, headers)
        for row in rows:
            ws.append([str(row.get(h, "")) for h in headers])
        self._autofit(ws)

    @staticmethod
    def _write_headers(ws: object, headers: list[str]) -> None:
        from openpyxl.worksheet.worksheet import Worksheet

        sheet: Worksheet = ws  # type: ignore[assignment]
        sheet.append(headers)
        header_row = sheet.max_row
        for col_idx, _ in enumerate(headers, start=1):
            cell = sheet.cell(row=header_row, column=col_idx)
            cell.font = _HEADER_FONT
            cell.fill = _HEADER_FILL

    @staticmethod
    def _autofit(ws: object) -> None:
        from openpyxl.worksheet.worksheet import Worksheet

        sheet: Worksheet = ws  # type: ignore[assignment]
        for col_cells in sheet.columns:  # type: ignore[union-attr]
            max_len = max((len(str(c.value or "")) for c in col_cells), default=10)
            col_letter = get_column_letter(col_cells[0].column)  # type: ignore[index]
            sheet.column_dimensions[col_letter].width = min(max_len + 4, 60)
