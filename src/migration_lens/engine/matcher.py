"""
Matcher — composite key engine and duplicate detector.

Builds a synthetic ``__key__`` column by normalizing and concatenating the
configured key fields. Keys are normalized before joining: stripped of
whitespace, lowercased, and dates formatted consistently.

Duplicate detection runs *before* matching to report non-unique keys in
both source and target datasets.
"""

from __future__ import annotations

import polars as pl


class KeyEngine:
    """Builds a composite key column on a Polars DataFrame.

    Parameters
    ----------
    key_fields:
        Ordered list of column names that form the composite key.
    separator:
        String used to join key components. Default ``"|"``.
    """

    def __init__(self, key_fields: list[str], separator: str = "|") -> None:
        self.key_fields = key_fields
        self.separator = separator

    def add_key_column(self, df: pl.DataFrame) -> pl.DataFrame:
        """Return *df* with a new ``__key__`` column appended.

        The key is built by normalizing each key field (strip, lowercase) and
        joining them with :attr:`separator`. No row iteration — pure Polars
        expressions.

        Parameters
        ----------
        df:
            Input DataFrame. Must contain all :attr:`key_fields`.

        Returns
        -------
        pl.DataFrame
            DataFrame with ``__key__`` column added.

        Raises
        ------
        ValueError
            If any key field is missing from *df*.
        """
        raise NotImplementedError("KeyEngine.add_key_column() — implemented in Phase 1")

    def normalize_field(self, series: pl.Series) -> pl.Series:
        """Normalize a single field for key construction.

        Normalization steps: strip whitespace → lowercase → cast to string.

        Parameters
        ----------
        series:
            Input Polars Series.

        Returns
        -------
        pl.Series
            Normalized string Series.
        """
        raise NotImplementedError("KeyEngine.normalize_field() — implemented in Phase 1")


class DuplicateDetector:
    """Detect records with non-unique composite keys in a DataFrame.

    Parameters
    ----------
    key_column:
        Name of the composite key column. Default ``"__key__"``.
    """

    def __init__(self, key_column: str = "__key__") -> None:
        self.key_column = key_column

    def find_duplicates(self, df: pl.DataFrame) -> pl.DataFrame:
        """Return all rows whose ``__key__`` appears more than once.

        Parameters
        ----------
        df:
            DataFrame with a ``__key__`` column already added by
            :class:`KeyEngine`.

        Returns
        -------
        pl.DataFrame
            Subset of *df* containing only duplicate-key rows, with a
            ``__duplicate_count__`` column showing how many times the key
            appears.
        """
        raise NotImplementedError(
            "DuplicateDetector.find_duplicates() — implemented in Phase 1"
        )

    def has_duplicates(self, df: pl.DataFrame) -> bool:
        """Return True if *df* contains any duplicate keys.

        Parameters
        ----------
        df:
            DataFrame with a ``__key__`` column.
        """
        raise NotImplementedError(
            "DuplicateDetector.has_duplicates() — implemented in Phase 1"
        )
