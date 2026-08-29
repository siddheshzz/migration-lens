"""
CsvReporter — writes validation results as multiple CSV files.

Produces separate CSVs for: summary, missing records, extra records,
field mismatches, duplicates, and quality issues. Suitable for import
into spreadsheet tools or other automation.
"""

from __future__ import annotations

from pathlib import Path


class CsvReporter:
    """Write a ``ValidationResult`` to a set of CSV files.

    Parameters
    ----------
    output_dir:
        Directory where CSV files will be written. Created if it does not exist.
    """

    def __init__(self, output_dir: str | Path) -> None:
        self.output_dir = Path(output_dir)

    def write(self, result: object) -> list[Path]:
        """Write all result sections to separate CSV files.

        Parameters
        ----------
        result:
            A ``ValidationResult`` instance.

        Returns
        -------
        list[Path]
            Paths to all written CSV files.
        """
        raise NotImplementedError("CsvReporter.write() — implemented in Phase 3")
