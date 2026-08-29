"""
JsonReporter — writes the canonical machine-readable validation report.

JSON is the primary output format for programmatic consumption.
All other reporters are views derived from this format.
"""

from __future__ import annotations

import json
from pathlib import Path


class JsonReporter:
    """Serialize a ``ValidationResult`` to a JSON file.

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

    def write(self, result: object) -> Path:
        """Serialize *result* to JSON and write to :attr:`output_path`.

        Parameters
        ----------
        result:
            A ``ValidationResult`` instance (or any Pydantic model).

        Returns
        -------
        Path
            The path to the written file.
        """
        raise NotImplementedError("JsonReporter.write() — implemented in Phase 3")
