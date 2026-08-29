"""
profile command — inspect a data file's schema, row count, and column statistics.

Usage:
    migration-lens profile data.csv
    migration-lens profile data.xlsx --sheet Sheet1
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

app = typer.Typer(help="Inspect a data file's schema and column statistics.")


@app.callback(invoke_without_command=True)
def profile(
    file: Path = typer.Argument(
        ...,
        help="Path to the data file (CSV, XLSX, or Parquet).",
        exists=True,
    ),
    sheet: Optional[str] = typer.Option(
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
    raise NotImplementedError(
        "profile command — implemented in Phase 4"
    )
