"""
report command — generate formatted reports from a results JSON file.

Usage:
    migration-lens report --input results.json --format excel
    migration-lens report --input results.json --format html --output report.html
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import typer
from rich.console import Console

app = typer.Typer(help="Generate formatted reports from a validation results JSON file.")

_console = Console()
_err = Console(stderr=True)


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
    output: Path | None = typer.Option(
        None,
        "--output",
        "-o",
        help="Output file/directory path. Defaults to same directory as --input.",
    ),
) -> None:
    """Read *input* results JSON and write a report in the specified *format*.

    Reports are pure views of the structured results — no re-computation.
    """
    from migration_lens.models.results import ValidationResult
    from migration_lens.reporting.csv import CsvReporter
    from migration_lens.reporting.excel import ExcelReporter
    from migration_lens.reporting.html import HtmlReporter
    from migration_lens.reporting.json import JsonReporter

    fmt = format.lower().strip()
    if fmt not in ("json", "csv", "excel", "html"):
        _err.print(f"[red]Unknown format '{fmt}'. Choose from: json, csv, excel, html.[/red]")
        raise typer.Exit(code=1)

    # Load and validate the results JSON
    try:
        raw = json.loads(input.read_text(encoding="utf-8"))
        result = ValidationResult.model_validate(raw)
    except Exception as exc:
        _err.print(f"[red]Failed to load results JSON: {exc}[/red]")
        raise typer.Exit(code=1) from exc

    input_stem = input.stem
    input_dir = input.parent

    try:
        if fmt == "json":
            out = output or (input_dir / f"{input_stem}_report.json")
            written = JsonReporter(out).write(result)
            _console.print(f"[green]JSON report written:[/green] {written}")

        elif fmt == "csv":
            out_dir = output or (input_dir / f"{input_stem}_csv")
            paths = CsvReporter(out_dir).write(result)
            _console.print(f"[green]CSV report written to:[/green] {out_dir}")
            for p in paths:
                _console.print(f"  {p.name}")

        elif fmt == "excel":
            out = output or (input_dir / f"{input_stem}_report.xlsx")
            written = ExcelReporter(out).write(result)
            _console.print(f"[green]Excel report written:[/green] {written}")

        elif fmt == "html":
            out = output or (input_dir / f"{input_stem}_report.html")
            written = HtmlReporter(out).write(result)
            _console.print(f"[green]HTML report written:[/green] {written}")

    except Exception as exc:
        _err.print(f"[red]Report generation failed: {exc}[/red]")
        sys.exit(1)
