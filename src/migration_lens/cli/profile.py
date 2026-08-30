"""
profile command — inspect a data file's schema, row count, and column statistics.

Usage:
    migration-lens profile data.csv
    migration-lens profile data.xlsx --sheet Sheet1
    migration-lens profile data.parquet
"""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(help="Inspect a data file's schema and column statistics.")

_console = Console()
_err = Console(stderr=True)


@app.callback(invoke_without_command=True)
def profile(
    file: Path = typer.Argument(
        ...,
        help="Path to the data file (CSV, XLSX, or Parquet).",
        exists=True,
    ),
    sheet: str | None = typer.Option(
        None,
        "--sheet",
        "-s",
        help="Sheet name for XLSX files.",
    ),
    sample: int = typer.Option(
        5,
        "--sample",
        "-n",
        help="Number of sample rows to display.",
    ),
) -> None:
    """Print schema, row count, null counts, and sample rows for *file*.

    Useful for understanding a new data source before writing a config.
    """
    import polars as pl

    from migration_lens.connectors.base import ConnectorFactory
    from migration_lens.connectors.csv import CsvConnector  # noqa: F401
    from migration_lens.connectors.parquet import ParquetConnector  # noqa: F401
    from migration_lens.connectors.xlsx import XlsxConnector  # noqa: F401

    suffix = file.suffix.lower()
    type_map = {
        ".csv": "csv",
        ".tsv": "tsv",
        ".xlsx": "xlsx",
        ".xls": "xlsx",
        ".parquet": "parquet",
    }
    connector_type = type_map.get(suffix)
    if connector_type is None:
        _err.print(f"[red]Unsupported file type: '{suffix}'. Supported: csv, tsv, xlsx, parquet.[/red]")
        raise typer.Exit(code=1)

    kwargs: dict[str, object] = {"path": str(file)}
    if sheet and connector_type in ("xlsx",):
        kwargs["sheet_name"] = sheet

    try:
        connector = ConnectorFactory.create(connector_type, **kwargs)
        df = connector.read()
    except Exception as exc:
        _err.print(f"[red]Failed to read file: {exc}[/red]")
        raise typer.Exit(code=1) from exc

    n_rows, n_cols = df.shape

    # --- Summary ---
    _console.print(f"\n[bold]File:[/bold] {file}")
    _console.print(f"[bold]Rows:[/bold] {n_rows:,}   [bold]Columns:[/bold] {n_cols}")

    # --- Schema + null counts ---
    schema_table = Table(title="Schema", show_lines=False)
    schema_table.add_column("Column", style="bold")
    schema_table.add_column("Type")
    schema_table.add_column("Nulls", justify="right")
    schema_table.add_column("Null %", justify="right")
    schema_table.add_column("Unique", justify="right")

    for col_name, dtype in df.schema.items():
        null_count = df[col_name].null_count()
        null_pct = f"{null_count / n_rows * 100:.1f}%" if n_rows > 0 else "—"
        try:
            unique_count = df[col_name].n_unique()
        except Exception:
            unique_count = "—"
        schema_table.add_row(
            col_name,
            str(dtype),
            str(null_count),
            null_pct,
            str(unique_count),
        )

    _console.print(schema_table)

    # --- Sample rows ---
    if sample > 0 and n_rows > 0:
        sample_df = df.head(sample)
        sample_table = Table(title=f"Sample ({min(sample, n_rows)} rows)", show_lines=True)
        for col_name in sample_df.columns:
            sample_table.add_column(col_name, overflow="fold", max_width=30)
        for row in sample_df.to_dicts():
            sample_table.add_row(*[str(v) if v is not None else "[dim]null[/dim]" for v in row.values()])
        _console.print(sample_table)
