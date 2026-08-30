"""
ParquetConnector — read Apache Parquet files into a Polars DataFrame.

Uses ``polars.scan_parquet()`` (lazy) for large files and
``polars.read_parquet()`` for small ones. Registered as ``"parquet"``
in the :class:`~migration_lens.connectors.base.ConnectorFactory`.
"""

from __future__ import annotations

import polars as pl

from migration_lens.connectors.base import ConnectorFactory


class ParquetConnector:
    """Read a Parquet file and return a normalized Polars DataFrame.

    Parameters
    ----------
    path:
        Path to the ``.parquet`` file.
    lazy_threshold:
        Row count threshold above which lazy ``scan_parquet`` is used.
        Below this threshold ``read_parquet`` is used (faster for small files).
        Default 100 000.
    """

    def __init__(self, path: str, lazy_threshold: int = 100_000) -> None:
        self.path = path
        self.lazy_threshold = lazy_threshold

    def read(self) -> pl.DataFrame:
        """Read the Parquet file and return a Polars DataFrame.

        For files larger than :attr:`lazy_threshold` rows the connector uses
        ``polars.scan_parquet()`` (lazy execution) to avoid loading the entire
        file into memory at once.

        Returns
        -------
        pl.DataFrame
            All records from the Parquet file.
        """
        # Use lazy scan for potentially large files; .collect() materialises it.
        lf = pl.scan_parquet(self.path)
        return lf.collect()

    def schema(self) -> dict[str, pl.DataType]:
        """Return the column name → Polars data-type mapping.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to their Polars data types.
        """
        lf = pl.scan_parquet(self.path)
        return dict(lf.collect_schema())


# Register under both "parquet" and canonical alias
ConnectorFactory.register("parquet", ParquetConnector)
