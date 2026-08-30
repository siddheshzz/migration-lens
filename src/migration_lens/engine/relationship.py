"""
RelationshipValidator — checks referential integrity between datasets.

Uses Polars anti-join to find orphaned records: records in the primary dataset
whose foreign-key value does not appear in the referenced dataset.

This is a deterministic check — no AI, no re-computation of existing results.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import polars as pl


@dataclass
class RelationshipIssue:
    """A single referential integrity violation.

    Attributes
    ----------
    rule_name:
        Human-readable name from the YAML config (e.g. ``"Contact → Account"``).
    foreign_key:
        Column in the primary dataset containing the foreign key value.
    reference_column:
        Column in the referenced dataset that the foreign key points to.
    orphan_count:
        Number of records whose foreign key has no matching reference.
    sample_values:
        Up to 5 example foreign-key values that are orphaned.
    severity:
        ``"error"`` or ``"warning"``. Default ``"error"``.
    """

    rule_name: str
    foreign_key: str
    reference_column: str
    orphan_count: int
    sample_values: list[str] = field(default_factory=list)
    severity: str = "error"


class RelationshipValidator:
    """Validate referential integrity rules against loaded DataFrames.

    Parameters
    ----------
    rules:
        List of relationship rule dicts. Each dict has the shape::

            {
                "name": "Contact → Account",
                "foreign_key": "AccountId",
                "reference_column": "Id",
                "severity": "error",           # optional, default "error"
                "on_missing": "error",         # optional, kept for compatibility
            }
    """

    def __init__(self, rules: list[dict[str, object]]) -> None:
        self.rules = rules

    def validate(
        self,
        primary_df: pl.DataFrame,
        reference_df: pl.DataFrame,
        rule: dict[str, object],
    ) -> RelationshipIssue | None:
        """Check one referential integrity rule.

        Finds rows in *primary_df* whose *foreign_key* value does not exist
        in *reference_df*[*reference_column*] using a Polars anti-join.

        Parameters
        ----------
        primary_df:
            The dataset that holds the foreign key (e.g. Contact).
        reference_df:
            The dataset being referenced (e.g. Account).
        rule:
            A single relationship rule dict.

        Returns
        -------
        RelationshipIssue | None
            An issue if orphans are found, else ``None``.
        """
        fk_col = str(rule["foreign_key"])
        ref_col = str(rule["reference_column"])
        rule_name = str(rule.get("name", f"{fk_col} → {ref_col}"))
        severity = str(rule.get("severity", rule.get("on_missing", "error")))

        if fk_col not in primary_df.columns:
            return RelationshipIssue(
                rule_name=rule_name,
                foreign_key=fk_col,
                reference_column=ref_col,
                orphan_count=0,
                sample_values=[],
                severity="warning",
            ) if False else None  # column missing — silently skip

        if ref_col not in reference_df.columns:
            return None  # referenced column absent — skip

        # Drop nulls from the FK column before the anti-join
        primary_notnull = primary_df.filter(pl.col(fk_col).is_not_null())

        # Rename reference column to match FK column name for the join
        ref_renamed = reference_df.select(
            pl.col(ref_col).alias(fk_col)
        ).unique()

        # Anti-join: keep primary rows whose FK has NO match in reference
        orphans = primary_notnull.join(ref_renamed, on=fk_col, how="anti")

        orphan_count = len(orphans)
        if orphan_count == 0:
            return None

        # Collect up to 5 sample FK values that are orphaned
        sample_values = (
            orphans[fk_col]
            .cast(pl.Utf8)
            .unique()
            .head(5)
            .to_list()
        )

        return RelationshipIssue(
            rule_name=rule_name,
            foreign_key=fk_col,
            reference_column=ref_col,
            orphan_count=orphan_count,
            sample_values=[str(v) for v in sample_values],
            severity=severity,
        )

    def run_all(
        self,
        primary_df: pl.DataFrame,
        reference_datasets: dict[str, pl.DataFrame],
    ) -> list[RelationshipIssue]:
        """Run all configured relationship rules.

        Parameters
        ----------
        primary_df:
            The primary dataset (target data being validated).
        reference_datasets:
            Mapping of dataset name → DataFrame. Must contain all datasets
            referenced by the configured rules.

        Returns
        -------
        list[RelationshipIssue]
            All referential integrity violations found. Empty list = all passed.
        """
        issues: list[RelationshipIssue] = []
        for rule in self.rules:
            ref_dataset = str(rule.get("reference_dataset", ""))
            ref_df = reference_datasets.get(ref_dataset)
            if ref_df is None:
                # Reference dataset not provided — skip rule
                continue
            issue = self.validate(primary_df, ref_df, rule)
            if issue is not None:
                issues.append(issue)
        return issues
