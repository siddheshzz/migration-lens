"""
RelationshipEngine — validates referential integrity between related datasets.

Uses Polars anti-joins to detect orphan records, broken foreign-key references,
and parent/child count violations. Results appear as ``relationship_issues``
in the final ValidationResult.

Relationship rules are defined in the YAML config under the ``relationships``
section — no Python code changes required to add a new check.
"""

from __future__ import annotations

from dataclasses import dataclass

import polars as pl


@dataclass
class RelationshipIssue:
    """A single referential integrity violation.

    Attributes
    ----------
    rule_name:
        Human-readable name of the relationship rule that failed.
    issue_type:
        One of: ``"orphan"``, ``"missing_parent"``, ``"count_mismatch"``.
    child_dataset:
        Name of the child dataset.
    parent_dataset:
        Name of the parent/referenced dataset.
    foreign_key:
        The foreign-key column in the child dataset.
    reference_key:
        The referenced key column in the parent dataset.
    affected_count:
        Number of records affected by this issue.
    sample_keys:
        Sample of offending key values (max 10) for reporting.
    """

    rule_name: str
    issue_type: str
    child_dataset: str
    parent_dataset: str
    foreign_key: str
    reference_key: str
    affected_count: int
    sample_keys: list[str]


class RelationshipEngine:
    """Validate referential integrity constraints between two DataFrames.

    Parameters
    ----------
    rules:
        List of relationship rule dicts parsed from the YAML config.
    """

    def __init__(self, rules: list[dict[str, object]]) -> None:
        self.rules = rules

    def validate(
        self,
        datasets: dict[str, pl.DataFrame],
    ) -> list[RelationshipIssue]:
        """Run all configured relationship rules against the provided datasets.

        Parameters
        ----------
        datasets:
            Dict mapping dataset name → DataFrame. All referenced dataset names
            must be present.

        Returns
        -------
        list[RelationshipIssue]
            One issue per violation found. Empty list means all checks passed.
        """
        raise NotImplementedError(
            "RelationshipEngine.validate() — implemented in Phase 6"
        )

    def check_orphans(
        self,
        child_df: pl.DataFrame,
        parent_df: pl.DataFrame,
        foreign_key: str,
        reference_key: str,
    ) -> pl.DataFrame:
        """Return child records whose foreign key has no match in the parent.

        Uses Polars anti-join — no row iteration.

        Parameters
        ----------
        child_df:
            Child dataset DataFrame.
        parent_df:
            Parent dataset DataFrame.
        foreign_key:
            Column in *child_df* that references *parent_df*.
        reference_key:
            Column in *parent_df* being referenced.

        Returns
        -------
        pl.DataFrame
            Orphan child records.
        """
        raise NotImplementedError(
            "RelationshipEngine.check_orphans() — implemented in Phase 6"
        )
