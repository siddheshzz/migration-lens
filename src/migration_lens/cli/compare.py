"""
compare command — quick inline comparison of two files without a full YAML config.

Usage:
    migration-lens compare source.csv target.csv --keys id
    migration-lens compare source.xlsx target.xlsx --keys account_id,name
"""

from __future__ import annotations

from pathlib import Path

import typer

app = typer.Typer(help="Quick inline compare of two files without a full YAML config.")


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
) -> None:
    """Compare *source* and *target* files using the specified key columns.

    Unlike the ``validate`` command, no YAML config is required. Field mappings
    default to column-name equality. Use ``validate`` for production runs.
    """
    raise NotImplementedError(
        "compare command — implemented in Phase 1"
    )
