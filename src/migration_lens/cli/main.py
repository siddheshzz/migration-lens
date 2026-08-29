"""
CLI entry point — assembles the Typer application and registers all sub-commands.
"""

from __future__ import annotations

import typer

from migration_lens.cli.benchmark import app as benchmark_app
from migration_lens.cli.compare import app as compare_app
from migration_lens.cli.profile import app as profile_app
from migration_lens.cli.report import app as report_app
from migration_lens.cli.validate import app as validate_app

app = typer.Typer(
    name="migration-lens",
    help=(
        "Migration Lens — configuration-driven data reconciliation and "
        "data-quality framework for validating large-scale data migrations."
    ),
    no_args_is_help=True,
    rich_markup_mode="rich",
)

app.add_typer(validate_app, name="validate")
app.add_typer(compare_app, name="compare")
app.add_typer(profile_app, name="profile")
app.add_typer(report_app, name="report")
app.add_typer(benchmark_app, name="benchmark")


def main() -> None:
    """CLI entry point registered in pyproject.toml."""
    app()


if __name__ == "__main__":
    main()
