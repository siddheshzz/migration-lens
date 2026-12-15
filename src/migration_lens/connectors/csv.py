"""
CsvConnector — reads delimited text files and returns a ``polars.DataFrame``.

Supports CSV, TSV, and any single-character delimiter. Uses Polars' native
``read_csv`` / ``scan_csv`` (lazy mode for files > 50 MB).
"""

from __future__ import annotations

from pathlib import Path

import polars as pl

from migration_lens.connectors.base import ConnectorFactory


class CsvConnector:
    """Read a CSV (or TSV) file and return a normalized ``polars.DataFrame``.

    Parameters
    ----------
    path:
        Path to the delimited file.
    delimiter:
        Column separator. Defaults to ``,``.
    encoding:
        File encoding. Defaults to ``"utf8"``.
    lazy_threshold_mb:
        Files larger than this (in MiB) use ``scan_csv`` (lazy). Default 50.
    infer_schema:
        If ``False``, every column is read as text (keeps leading zeros in IDs
        and phone numbers). Default ``True``.
    """

    def __init__(
        self,
        path: str | Path,
        delimiter: str = ",",
        encoding: str = "utf8",
        lazy_threshold_mb: int = 50,
        infer_schema: bool = True,
    ) -> None:
        self.path = Path(path)
        self.infer_schema = infer_schema
        self.delimiter = delimiter
        self.encoding = encoding
        self.lazy_threshold_mb = lazy_threshold_mb

    def read(self) -> pl.DataFrame:
        """Read the CSV file and return a ``polars.DataFrame``.

        Uses lazy evaluation for files exceeding *lazy_threshold_mb*.

        Returns
        -------
        pl.DataFrame
            All records from the CSV file.
        """
        file_size_mb = self.path.stat().st_size / (1024 * 1024)
        separator = "\t" if self.delimiter == "tsv" else self.delimiter
        infer_len = 10000 if self.infer_schema else 0

        if file_size_mb > self.lazy_threshold_mb:
            return pl.scan_csv(
                self.path,
                separator=separator,
                encoding=self.encoding,  # type: ignore[arg-type]
                infer_schema_length=infer_len,
            ).collect()

        return pl.read_csv(
            self.path,
            separator=separator,
            encoding=self.encoding,  # type: ignore[arg-type]
            infer_schema_length=infer_len,
            null_values=["", "NULL", "null", "N/A", "NA"],
        )

    def schema(self) -> dict[str, pl.DataType]:
        """Infer and return the column schema without loading all rows.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to inferred Polars data types.
        """
        return pl.read_csv(
            self.path,
            separator="\t" if self.delimiter == "tsv" else self.delimiter,
            encoding=self.encoding,  # type: ignore[arg-type]
            n_rows=1,
        ).schema


# Register with the factory
ConnectorFactory.register("csv", CsvConnector)
ConnectorFactory.register("tsv", CsvConnector)
