"""
compare command — quick inline comparison of two files without a full YAML config.

Usage:
    migration-lens compare source.csv target.csv --keys id
    migration-lens compare source.xlsx target.xlsx --keys account_id,name
"""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(help="Quick inline compare of two files without a full YAML config.")
console = Console()


@app.callback(invoke_without_command=True)
def compare(
    source: Path = typer.Argument(
        ...,
        help="Path to the source file (CSV or XLSX).",
        exists=True,
    ),
    target: Path = typer.Argument(
        ...,
        help="Path to the target file (CSV or XLSX).",
        exists=True,
    ),
    keys: str = typer.Option(
        ...,
        "--keys",
        "-k",
        help="Comma-separated list of key column names.",
    ),
    output: str = typer.Option(
        "json",
        "--output",
        "-o",
        help="Output format: json or table.",
    ),
    fail_on_mismatch: bool = typer.Option(
        True,
        "--fail-on-mismatch/--no-fail-on-mismatch",
        help="Exit with code 1 if any mismatches are found.",
    ),
) -> None:
    """Compare *source* and *target* files using the specified key columns.

    Unlike the ``validate`` command, no YAML config is required. Field mappings
    default to column-name equality. Use ``validate`` for production runs.
    """
    import polars as pl

    from migration_lens.connectors.base import ConnectorFactory
    from migration_lens.connectors.csv import CsvConnector  # noqa: F401
    from migration_lens.connectors.xlsx import XlsxConnector  # noqa: F401
    from migration_lens.engine.comparator import Comparator
    from migration_lens.engine.matcher import KeyEngine
    from migration_lens.engine.reconciler import Reconciler

    key_fields = [k.strip() for k in keys.split(",")]

    def _load(path: Path) -> pl.DataFrame:
        suffix = path.suffix.lower()
        if suffix in (".xlsx", ".xls"):
            connector = ConnectorFactory.create("xlsx", path=str(path))
        else:
            connector = ConnectorFactory.create("csv", path=str(path))
        return connector.read()  # type: ignore[return-value]

    console.print(f"[bold]Comparing[/bold] {source.name} → {target.name} on keys: {key_fields}")

    try:
        source_df = _load(source)
        target_df = _load(target)
    except Exception as exc:
        console.print(f"[red]Load error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    key_engine = KeyEngine(key_fields)
    source_df = key_engine.add_key_column(source_df)
    target_df = key_engine.add_key_column(target_df)

    reconciler = Reconciler()
    rec = reconciler.reconcile(source_df, target_df)

    # Auto-detect shared columns for comparison
    shared_cols = [
        c for c in source_df.columns
        if c != "__key__" and c in target_df.columns
    ]
    field_mappings = [{"source": c, "target": c} for c in shared_cols]

    comparator = Comparator(field_mappings)
    mismatches = comparator.compare(rec.matched)

    passed = rec.missing_count == 0 and rec.extra_count == 0 and len(mismatches) == 0

    # Print summary table
    table = Table(title="Comparison Summary", show_header=True)
    table.add_column("Metric", style="bold")
    table.add_column("Count", justify="right")
    table.add_row("Source records", str(rec.source_count))
    table.add_row("Target records", str(rec.target_count))
    table.add_row("Matched", str(rec.matched_count))
    table.add_row("Missing", str(rec.missing_count))
    table.add_row("Extra", str(rec.extra_count))
    table.add_row("Field mismatches", str(len(mismatches)))
    console.print(table)

    status = "[bold green]PASS[/bold green]" if passed else "[bold red]FAIL[/bold red]"
    console.print(f"\nResult: {status}")

    if fail_on_mismatch and not passed:
        raise typer.Exit(code=1)
