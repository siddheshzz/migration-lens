"""
HtmlReporter — generates a self-contained, single-file HTML report.

Uses a Jinja2 template (``templates/report.html.j2``) to render a human-readable
HTML page with summary statistics, mismatch tables, and quality issue tables.
The output is a single file with all styling inline — no external dependencies.
"""

from __future__ import annotations

from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from migration_lens.models.results import ValidationResult

_DEFAULT_TEMPLATE_DIR = Path(__file__).parent / "templates"
_DEFAULT_TEMPLATE_NAME = "report.html.j2"


class HtmlReporter:
    """Render a :class:`~migration_lens.models.results.ValidationResult` to a self-contained HTML report.

    Parameters
    ----------
    output_path:
        Destination ``.html`` file path.
    template_path:
        Path to the Jinja2 template. Defaults to the bundled
        ``templates/report.html.j2``.
    """

    def __init__(
        self,
        output_path: str | Path,
        template_path: str | Path | None = None,
    ) -> None:
        self.output_path = Path(output_path)
        self.template_path = Path(template_path) if template_path else None

    def write(self, result: ValidationResult) -> Path:
        """Render *result* using the Jinja2 template and write HTML to disk.

        Parameters
        ----------
        result:
            A :class:`~migration_lens.models.results.ValidationResult` instance.

        Returns
        -------
        Path
            Path to the written ``.html`` file.
        """
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

        if self.template_path is not None:
            template_dir = self.template_path.parent
            template_name = self.template_path.name
        else:
            template_dir = _DEFAULT_TEMPLATE_DIR
            template_name = _DEFAULT_TEMPLATE_NAME

        env = Environment(
            loader=FileSystemLoader(str(template_dir)),
            autoescape=True,
        )
        template = env.get_template(template_name)

        summary = result.summary
        # Collect unique column names for the missing/extra record tables
        missing_columns = list(result.missing_records[0].keys()) if result.missing_records else []
        extra_columns = list(result.extra_records[0].keys()) if result.extra_records else []

        context = {
            "report": {
                "run_id": result.run_id,
                "config_name": result.config_name,
                "engine_version": result.engine_version,
                "generated_at": str(result.completed_at or result.started_at),
                "passed": summary.passed,
                "source_count": summary.source_count,
                "target_count": summary.target_count,
                "matched_count": summary.matched_count,
                "missing_count": summary.missing_count,
                "extra_count": summary.extra_count,
                "duplicate_count": summary.duplicate_count_source + summary.duplicate_count_target,
                "mismatch_count": summary.mismatch_count,
                "quality_issue_count": summary.quality_issue_count,
                "field_mismatches": [m.model_dump() for m in result.field_mismatches],
                "missing_records": [list(row.values()) for row in result.missing_records],
                "missing_columns": missing_columns,
                "extra_records": [list(row.values()) for row in result.extra_records],
                "extra_columns": extra_columns,
                "quality_issues": result.quality_issues,
            }
        }

        html = template.render(**context)
        self.output_path.write_text(html, encoding="utf-8")
        return self.output_path
