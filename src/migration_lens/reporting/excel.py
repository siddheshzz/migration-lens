"""
ExcelReporter — writes validation results to a multi-sheet Excel workbook.

Uses ``openpyxl`` to produce a workbook with named sheets:
  - Summary
  - Missing Records
  - Extra Records
  - Duplicates
  - Field Mismatches
  - Data Quality Issues

XLSX is an output format only — it is never used as internal data storage.
"""

from __future__ import annotations

from pathlib import Path


class ExcelReporter:
    """Write a ``ValidationResult`` to a multi-sheet Excel workbook.

    Parameters
    ----------
    output_path:
        Destination ``.xlsx`` file path.
    """

    def __init__(self, output_path: str | Path) -> None:
        self.output_path = Path(output_path)

    def write(self, result: object) -> Path:
        """Serialize *result* to an Excel workbook.

        Parameters
        ----------
        result:
            A ``ValidationResult`` instance.

        Returns
        -------
        Path
            Path to the written ``.xlsx`` file.
        """
        raise NotImplementedError("ExcelReporter.write() — implemented in Phase 3")
