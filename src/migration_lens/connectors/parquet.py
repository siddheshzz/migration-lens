"""
ParquetConnector — reads Parquet files and returns a ``polars.DataFrame``.

Parquet is the preferred high-performance format for large datasets.
Uses ``polars.scan_parquet`` (lazy) for all reads, collecting only when needed.
"""

from __future__ import annotations

from pathlib import Path

import polars as pl

from migration_lens.connectors.base import ConnectorFactory


class ParquetConnector:
    """Read a Parquet file and return a ``polars.DataFrame``.

    Parameters
    ----------
    path:
        Path to the ``.parquet`` file or directory of Parquet shards.
    columns:
        Optional list of column names to project (pushdown). Reads all if None.
    """

    def __init__(
        self,
        path: str | Path,
        columns: list[str] | None = None,
    ) -> None:
        self.path = Path(path)
        self.columns = columns

    def read(self) -> pl.DataFrame:
        """Read the Parquet file using lazy evaluation and collect.

        Returns
        -------
        pl.DataFrame
            All (or projected) records from the Parquet file.
        """
        raise NotImplementedError("ParquetConnector.read() — implemented in Phase 4")

    def schema(self) -> dict[str, pl.DataType]:
        """Return the Parquet file schema without reading all data.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to Polars data types.
        """
        raise NotImplementedError("ParquetConnector.schema() — implemented in Phase 4")


# Register with the factory
ConnectorFactory.register("parquet", ParquetConnector)
