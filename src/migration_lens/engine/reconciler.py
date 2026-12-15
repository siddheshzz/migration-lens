"""
Reconciler — outer-join based record matching engine.

Matches source and target records by their ``__key__`` composite key column.
Row position is irrelevant. Produces three disjoint record sets:

- **Matched**: key exists in both source and target.
- **Missing**: key exists in source but not in target (records lost in migration).
- **Extra**: key exists in target but not in source (unexpected records in target).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import polars as pl


@dataclass
class ReconciliationResult:
    """Output of the Reconciler containing the three disjoint record sets.

    Attributes
    ----------
    matched:
        DataFrame of records present in both source and target (joined).
    missing:
        DataFrame of source records absent from the target.
    extra:
        DataFrame of target records absent from the source.
    source_count:
        Total rows in source (after duplicate handling).
    target_count:
        Total rows in target (after duplicate handling).
    """

    matched: pl.DataFrame
    missing: pl.DataFrame
    extra: pl.DataFrame
    source_count: int
    target_count: int
    duplicate_keys_source: pl.DataFrame = field(
        default_factory=lambda: pl.DataFrame()
    )
    duplicate_keys_target: pl.DataFrame = field(
        default_factory=lambda: pl.DataFrame()
    )

    @property
    def matched_count(self) -> int:
        """Number of matched records."""
        return len(self.matched)

    @property
    def missing_count(self) -> int:
        """Number of missing records (in source but not target)."""
        return len(self.missing)

    @property
    def extra_count(self) -> int:
        """Number of extra records (in target but not source)."""
        return len(self.extra)


class Reconciler:
    """Match source and target DataFrames on the ``__key__`` composite key.

    Uses a Polars outer join — no positional assumptions about row order.

    Parameters
    ----------
    key_column:
        Name of the composite key column. Default ``"__key__"``.
    """

    def __init__(self, key_column: str = "__key__") -> None:
        self.key_column = key_column

    def reconcile(
        self,
        source_df: pl.DataFrame,
        target_df: pl.DataFrame,
    ) -> ReconciliationResult:
        """Perform outer join and split into matched / missing / extra sets.

        Parameters
        ----------
        source_df:
            Source DataFrame with ``__key__`` column already added.
        target_df:
            Target DataFrame with ``__key__`` column already added.

        Returns
        -------
        ReconciliationResult
            Populated result with matched, missing, and extra DataFrames.
        """
        # Use anti-joins for missing/extra — simpler and correct without needing
        # to inspect null columns in a full outer join.

        # Missing: source rows whose key is NOT in target (and vice versa).
        # Anti-join the full frames directly: a null key never matches, so
        # unkeyable rows are kept here instead of silently disappearing.
        source_keys = source_df.select(self.key_column).drop_nulls().unique()
        target_keys = target_df.select(self.key_column).drop_nulls().unique()

        missing = source_df.join(target_keys, on=self.key_column, how="anti")
        extra = target_df.join(source_keys, on=self.key_column, how="anti")

        # Matched: inner join (deduplicated by key for the join itself)
        matched = source_df.join(
            target_df,
            on=self.key_column,
            how="inner",
            suffix="_target",
        )

        return ReconciliationResult(
            matched=matched,
            missing=missing,
            extra=extra,
            source_count=len(source_df),
            target_count=len(target_df),
        )
