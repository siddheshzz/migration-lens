"""
validate command — run a full deterministic migration validation.

Usage:
    migration-lens validate --config configs/contact.yaml
    migration-lens validate --config configs/contact.yaml --output results.json
    migration-lens validate --config configs/contact.yaml --format excel
"""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(help="Run a full migration validation from a YAML config file.")
console = Console()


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
    output: Path | None = typer.Option(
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
    from migration_lens.engine.orchestrator import ValidationOrchestrator, load_config

    try:
        migration_config = load_config(config)
    except Exception as exc:
        console.print(f"[red]Config error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    console.print(f"[bold]Migration Lens[/bold] — validating [cyan]{migration_config.name}[/cyan]")

    try:
        orchestrator = ValidationOrchestrator(migration_config)
        result = orchestrator.run()
    except Exception as exc:
        console.print(f"[red]Validation error:[/red] {exc}")
        raise typer.Exit(code=1) from exc

    # Print summary table
    summary = result.summary
    table = Table(title="Validation Summary", show_header=True)
    table.add_column("Metric", style="bold")
    table.add_column("Count", justify="right")
    table.add_row("Source records", str(summary.source_count))
    table.add_row("Target records", str(summary.target_count))
    table.add_row("Matched", str(summary.matched_count))
    table.add_row("Missing (source → target)", str(summary.missing_count))
    table.add_row("Extra (target only)", str(summary.extra_count))
    table.add_row("Duplicate keys (source)", str(summary.duplicate_count_source))
    table.add_row("Duplicate keys (target)", str(summary.duplicate_count_target))
    table.add_row("Field mismatches", str(summary.mismatch_count))
    console.print(table)

    status = "[bold green]PASS[/bold green]" if summary.passed else "[bold red]FAIL[/bold red]"
    console.print(f"\nResult: {status}")

    # Output results
    result_json = result.model_dump_json(indent=2)

    if output:
        output.write_text(result_json, encoding="utf-8")
        console.print(f"\nResults written to [cyan]{output}[/cyan]")
    else:
        if format == "json":
            print(result_json)

    if fail_on_mismatch and not summary.passed:
        raise typer.Exit(code=1)
