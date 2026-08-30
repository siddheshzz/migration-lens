"""
CsvReporter — writes validation results as multiple CSV files.

Produces separate CSVs for: summary, missing records, extra records,
field mismatches, duplicates, and quality issues. Suitable for import
into spreadsheet tools or other automation.
"""

from __future__ import annotations

import csv
from pathlib import Path

from migration_lens.models.results import ValidationResult


class CsvReporter:
    """Write a :class:`~migration_lens.models.results.ValidationResult` to a set of CSV files.

    Parameters
    ----------
    output_dir:
        Directory where CSV files will be written. Created if it does not exist.
    """

    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)

    def write(self, result: ValidationResult) -> list[Path]:
        """Write all result sections to separate CSV files.

        The following files are produced (only non-empty sections are written):

        - ``summary.csv``
        - ``field_mismatches.csv``
        - ``missing_records.csv``
        - ``extra_records.csv``
        - ``duplicate_keys_source.csv``
        - ``duplicate_keys_target.csv``
        - ``quality_issues.csv``

        Parameters
        ----------
        result:
            A :class:`~migration_lens.models.results.ValidationResult` instance.

        Returns
        -------
        list[Path]
            Paths to all written CSV files.
        """
        self.output_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []

        # --- summary.csv (always written) ---
        written.append(self._write_summary(result))

        # --- field_mismatches.csv ---
        if result.field_mismatches:
            p = self.output_dir / "field_mismatches.csv"
            rows = [m.model_dump() for m in result.field_mismatches]
            written.append(self._write_dicts(p, rows))

        # --- missing_records.csv ---
        if result.missing_records:
            p = self.output_dir / "missing_records.csv"
            written.append(self._write_dicts(p, result.missing_records))

        # --- extra_records.csv ---
        if result.extra_records:
            p = self.output_dir / "extra_records.csv"
            written.append(self._write_dicts(p, result.extra_records))

        # --- duplicate_keys_source.csv ---
        if result.duplicate_keys_source:
            p = self.output_dir / "duplicate_keys_source.csv"
            written.append(self._write_dicts(p, result.duplicate_keys_source))

        # --- duplicate_keys_target.csv ---
        if result.duplicate_keys_target:
            p = self.output_dir / "duplicate_keys_target.csv"
            written.append(self._write_dicts(p, result.duplicate_keys_target))

        # --- quality_issues.csv ---
        if result.quality_issues:
            p = self.output_dir / "quality_issues.csv"
            written.append(self._write_dicts(p, result.quality_issues))

        return written

    def _write_summary(self, result: ValidationResult) -> Path:
        p = self.output_dir / "summary.csv"
        summary = result.summary.model_dump()
        with p.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["metric", "value"])
            for key, value in summary.items():
                writer.writerow([key, value])
        return p

    @staticmethod
    def _write_dicts(path: Path, rows: list[dict[str, object]]) -> Path:
        if not rows:
            return path
        fieldnames = list(rows[0].keys())
        with path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        return path
