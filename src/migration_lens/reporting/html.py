"""
HtmlReporter — generates a self-contained, single-file HTML report.

Uses a Jinja2 template (``templates/report.html.j2``) to render a human-readable
HTML page with summary statistics, mismatch tables, and quality issue tables.
The output is a single file with all styling inline — no external dependencies.
"""

from __future__ import annotations

from pathlib import Path


class HtmlReporter:
    """Render a ``ValidationResult`` to a self-contained HTML report.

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

    def write(self, result: object) -> Path:
        """Render *result* using the Jinja2 template and write HTML to disk.

        Parameters
        ----------
        result:
            A ``ValidationResult`` instance.

        Returns
        -------
        Path
            Path to the written ``.html`` file.
        """
        raise NotImplementedError("HtmlReporter.write() — implemented in Phase 3")
