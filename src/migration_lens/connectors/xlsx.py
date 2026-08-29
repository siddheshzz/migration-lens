"""
XlsxConnector — reads Excel workbooks and returns a ``polars.DataFrame``.

XLSX is an **input/output format only** — never used as an internal processing
format. This connector loads the file via openpyxl and converts to Polars.
"""

from __future__ import annotations

from pathlib import Path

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
        raise NotImplementedError("XlsxConnector.read() — implemented in Phase 1")

    def schema(self) -> dict[str, pl.DataType]:
        """Return the column schema for the sheet.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to inferred Polars data types.
        """
        raise NotImplementedError("XlsxConnector.schema() — implemented in Phase 1")


# Register with the factory
ConnectorFactory.register("xlsx", XlsxConnector)
ConnectorFactory.register("excel", XlsxConnector)
