"""
benchmark command — run performance benchmarks on synthetic datasets.

Usage:
    migration-lens benchmark --size 10k
    migration-lens benchmark --size 100k --output docs/performance.md
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

app = typer.Typer(
    help="Run performance benchmarks and emit timing/memory metrics."
)


@app.callback(invoke_without_command=True)
def benchmark(
    size: str = typer.Option(
        "10k",
        "--size",
        "-s",
        help="Benchmark dataset size: 10k, 100k, 1m.",
    ),
    output: Optional[Path] = typer.Option(
        None,
        "--output",
        "-o",
        help="Append benchmark results to this file (Markdown).",
    ),
    config: Optional[Path] = typer.Option(
        None,
        "--config",
        "-c",
        help="Optional YAML config to benchmark. Uses synthetic data if omitted.",
    ),
) -> None:
    """Generate a synthetic dataset of *size* records and run the full pipeline.

    Emits per-stage timing (load, normalize, key-gen, match, compare, quality,
    report) and peak memory usage. Results must be recorded in docs/performance.md.
    """
    raise NotImplementedError(
        "benchmark command — implemented in Phase 4"
    )
