"""
validate command — run a full deterministic migration validation.

Usage:
    migration-lens validate --config configs/contact.yaml
    migration-lens validate --config configs/contact.yaml --output results.json
    migration-lens validate --config configs/contact.yaml --format excel
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

app = typer.Typer(help="Run a full migration validation from a YAML config file.")


@app.callback(invoke_without_command=True)
def validate(
    config: Path = typer.Option(
        ...,
        "--config",
        "-c",
        help="Path to the migration YAML configuration file.",
        exists=True,
        readable=True,
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Output file path for the results JSON. Defaults to stdout.",
    ),
    format: str = typer.Option(
        "json",
        "--format",
        "-f",
        help="Report format: json, csv, excel, html.",
    ),
    fail_on_mismatch: bool = typer.Option(
        True,
        "--fail-on-mismatch/--no-fail-on-mismatch",
        help="Exit with code 1 if any mismatches are found.",
    ),
) -> None:
    """Run a full migration validation from *config* and emit results.

    The validation is deterministic — identical inputs always produce
    identical outputs. AI analysis is advisory only and disabled by default.
    """
    raise NotImplementedError(
        "validate command — implemented in Phase 1"
    )
