"""
XlsxConnector — reads Excel workbooks and returns a ``polars.DataFrame``.

XLSX is an **input/output format only** — never used as an internal processing
format. This connector loads the file via openpyxl and converts to Polars.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import polars as pl

from migration_lens.connectors.base import ConnectorFactory


class XlsxConnector:
    """Read a single sheet from an Excel workbook.

    Parameters
    ----------
    path:
        Path to the ``.xlsx`` file.
    sheet:
        Sheet name or index. Defaults to the first sheet (index 0).
    header_row:
        1-based row number that contains column headers. Default 1.
    """

    def __init__(
        self,
        path: str | Path,
        sheet: str | int = 0,
        header_row: int = 1,
    ) -> None:
        self.path = Path(path)
        self.sheet = sheet
        self.header_row = header_row

    def read(self) -> pl.DataFrame:
        """Read the Excel sheet and return a ``polars.DataFrame``.

        Returns
        -------
        pl.DataFrame
            All records from the specified sheet.
        """
        import openpyxl  # type: ignore[import-untyped]

        wb = openpyxl.load_workbook(self.path, read_only=True, data_only=True)

        ws = wb.worksheets[self.sheet] if isinstance(self.sheet, int) else wb[self.sheet]

        rows = list(ws.iter_rows(values_only=True))
        wb.close()

        if not rows:
            return pl.DataFrame()

        # header_row is 1-based
        header_idx = self.header_row - 1
        headers = [str(c) if c is not None else f"col_{i}" for i, c in enumerate(rows[header_idx])]
        data_rows: list[dict[str, Any]] = [
            {headers[i]: cell for i, cell in enumerate(row)}
            for row in rows[header_idx + 1 :]
            if any(cell is not None for cell in row)
        ]

        return pl.DataFrame(data_rows, infer_schema_length=10000)

    def schema(self) -> dict[str, pl.DataType]:
        """Return the column schema for the sheet.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to inferred Polars data types.
        """
        return self.read().schema


# Register with the factory
ConnectorFactory.register("xlsx", XlsxConnector)
ConnectorFactory.register("excel", XlsxConnector)
