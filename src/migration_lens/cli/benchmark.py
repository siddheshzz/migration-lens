"""
benchmark command — run performance benchmarks on synthetic datasets.

Usage:
    migration-lens benchmark --size 10k
    migration-lens benchmark --size 100k --output docs/performance.md
"""

from __future__ import annotations

import sys
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

app = typer.Typer(
    help="Run performance benchmarks and emit timing/memory metrics."
)

_console = Console()
_err = Console(stderr=True)


@app.callback(invoke_without_command=True)
def benchmark(
    size: str = typer.Option(
        "10k",
        "--size",
        "-s",
        help="Benchmark dataset size: 10k, 100k, 1m.",
    ),
    output: Path | None = typer.Option(
        None,
        "--output",
        "-o",
        help="Append benchmark results to this Markdown file.",
    ),
    config: Path | None = typer.Option(
        None,
        "--config",
        "-c",
        help="Optional YAML config to benchmark. Uses synthetic data if omitted.",
    ),
) -> None:
    """Generate a synthetic dataset of *size* records and run the full pipeline.

    Emits per-stage timing (load, normalize, key-gen, match, compare, quality)
    and peak memory usage. Results are appended to ``docs/performance.md``
    when ``--output`` is given.
    """
    from migration_lens.engine.benchmark import BenchmarkRunner
    from migration_lens.engine.orchestrator import load_config

    n_str = size.lower().strip()

    if config:
        # Use provided config with real data
        try:
            cfg = load_config(config)
        except Exception as exc:
            _err.print(f"[red]Failed to load config: {exc}[/red]")
            raise typer.Exit(code=1) from exc
        runner = BenchmarkRunner(cfg, dataset_size=n_str)
    else:
        # Generate synthetic data and build a temp config
        import tempfile
        import uuid

        try:
            from scripts.generate_fixtures import _parse_size, generate  # type: ignore[import]
        except ImportError:
            _err.print("[red]Could not import generate_fixtures. Run from the project root.[/red]")
            raise typer.Exit(code=1)

        try:
            n = _parse_size(n_str)
        except ValueError:
            _err.print(f"[red]Invalid size '{size}'. Use e.g. 10k, 100k, 1m.[/red]")
            raise typer.Exit(code=1)

        with tempfile.TemporaryDirectory() as tmpdir:
            tmp = Path(tmpdir)
            generate(n, tmp, seed=42)
            cfg = _make_synthetic_config(tmp, n_str)
            runner = BenchmarkRunner(cfg, dataset_size=n_str)

            try:
                result = runner.run()
            except Exception as exc:
                _err.print(f"[red]Benchmark failed: {exc}[/red]")
                raise typer.Exit(code=1) from exc

            _print_table(result)
            if output:
                _append_markdown(result, output)
            return

    try:
        result = runner.run()
    except Exception as exc:
        _err.print(f"[red]Benchmark failed: {exc}[/red]")
        sys.exit(1)

    _print_table(result)
    if output:
        _append_markdown(result, output)


def _make_synthetic_config(tmp: Path, size_label: str) -> object:
    """Build a MigrationConfig pointing at the synthetic CSV files."""
    import yaml

    from migration_lens.engine.orchestrator import load_config

    config_data = {
        "name": f"Benchmark {size_label}",
        "source": {"type": "csv", "path": str(tmp / "source.csv")},
        "target": {"type": "csv", "path": str(tmp / "target.csv")},
        "key": {
            "source_fields": ["FirstName", "LastName", "DateOfBirth", "Phone"]
        },
        "field_mappings": [
            {"source": "Email", "target": "Email"},
            {"source": "Status", "target": "Status"},
        ],
    }
    config_path = tmp / "bench.yaml"
    config_path.write_text(yaml.dump(config_data), encoding="utf-8")
    return load_config(config_path)


def _print_table(result: object) -> None:
    from migration_lens.engine.benchmark import BenchmarkResult

    r: BenchmarkResult = result  # type: ignore[assignment]
    table = Table(title=f"Benchmark — {r.dataset_size} records", show_lines=True)
    table.add_column("Stage", style="bold")
    table.add_column("Time (ms)", justify="right")
    table.add_column("Peak Mem (KB)", justify="right")
    table.add_column("Rows", justify="right")

    for s in r.stages:
        table.add_row(s.name, f"{s.elapsed_ms:.1f}", f"{s.peak_memory_kb:.0f}", str(s.rows))

    table.add_section()
    table.add_row(
        "[bold]TOTAL[/bold]",
        f"[bold]{r.total_elapsed_ms:.1f}[/bold]",
        f"[bold]{r.peak_memory_kb:.0f}[/bold]",
        "",
    )
    _console.print(table)
    _console.print(f"[dim]Engine: {r.engine_version}  |  Run ID: {r.run_id}[/dim]")


def _append_markdown(result: object, output: Path) -> None:
    from migration_lens.engine.benchmark import BenchmarkResult

    r: BenchmarkResult = result  # type: ignore[assignment]
    output.parent.mkdir(parents=True, exist_ok=True)
    row = r.as_markdown_row()
    with output.open("a", encoding="utf-8") as fh:
        fh.write(row + "\n")
    _console.print(f"[green]Results appended to:[/green] {output}")
