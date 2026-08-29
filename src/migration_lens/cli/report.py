"""
report command — generate formatted reports from a results JSON file.

Usage:
    migration-lens report --input results.json --format excel
    migration-lens report --input results.json --format html --output report.html
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

app = typer.Typer(help="Generate formatted reports from a validation results JSON file.")


@app.callback(invoke_without_command=True)
def report(
    input: Path = typer.Option(
        ...,
        "--input",
        "-i",
        help="Path to the validation results JSON file.",
        exists=True,
    ),
    format: str = typer.Option(
        "excel",
        "--format",
        "-f",
        help="Report format: json, csv, excel, html.",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output file/directory path.",
    ),
) -> None:
    """Read *input* results JSON and write a report in the specified *format*.

    Reports are pure views of the structured results — no re-computation.
    """
    raise NotImplementedError(
        "report command — implemented in Phase 3"
    )
