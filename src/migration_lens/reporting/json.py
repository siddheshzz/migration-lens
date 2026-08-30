"""
JsonReporter — writes the canonical machine-readable validation report.

JSON is the primary output format for programmatic consumption.
All other reporters are views derived from this format.
"""

from __future__ import annotations

import json
from pathlib import Path

from migration_lens.models.results import ValidationResult


class JsonReporter:
    """Serialize a :class:`~migration_lens.models.results.ValidationResult` to a JSON file.

    Parameters
    ----------
    output_path:
        Destination file path for the JSON report.
    indent:
        JSON indentation level. Default 2.
    """

    def __init__(self, output_path: str | Path, indent: int = 2) -> None:
        self.output_path = Path(output_path)
        self.indent = indent

    def write(self, result: ValidationResult) -> Path:
        """Serialize *result* to JSON and write to :attr:`output_path`.

        Parameters
        ----------
        result:
            A :class:`~migration_lens.models.results.ValidationResult` instance.

        Returns
        -------
        Path
            The path to the written file.
        """
        self.output_path.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(result.model_dump_json())
        with self.output_path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=self.indent, default=str)
        return self.output_path
