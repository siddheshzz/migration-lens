"""Unit tests for the Comparator and TransformationEngine."""
from __future__ import annotations

import polars as pl

from migration_lens.engine.comparator import Comparator
from migration_lens.engine.matcher import KeyEngine
from migration_lens.engine.reconciler import Reconciler
from migration_lens.engine.transformations import TransformationEngine


class TestTransformationEngine:
    def test_value_map(self) -> None:
        engine = TransformationEngine([
            {"type": "value_map", "params": {"A": "Active", "I": "Inactive", "P": "Pending"}}
        ])
        s = pl.Series("Status", ["A", "I", "P", "A"])
        result = engine.apply(s)
        assert result.to_list() == ["Active", "Inactive", "Pending", "Active"]

    def test_value_map_passthrough_unmapped(self) -> None:
        engine = TransformationEngine([
            {"type": "value_map", "params": {"A": "Active"}}
        ])
        s = pl.Series("s", ["A", "X", "Y"])
        result = engine.apply(s)
        # A is mapped; X and Y pass through unchanged
        assert result[0] == "Active"
        assert result[1] == "X"
        assert result[2] == "Y"

    def test_trim(self) -> None:
        engine = TransformationEngine([{"type": "trim", "params": {}}])
        s = pl.Series("s", ["  hello  ", " world"])
        result = engine.apply(s)
        assert result.to_list() == ["hello", "world"]

    def test_lowercase(self) -> None:
        engine = TransformationEngine([{"type": "lowercase", "params": {}}])
        s = pl.Series("s", ["HELLO", "World"])
        result = engine.apply(s)
        assert result.to_list() == ["hello", "world"]

    def test_uppercase(self) -> None:
        engine = TransformationEngine([{"type": "uppercase", "params": {}}])
        s = pl.Series("s", ["hello", "world"])
        result = engine.apply(s)
        assert result.to_list() == ["HELLO", "WORLD"]

    def test_boolean_map(self) -> None:
        engine = TransformationEngine([
            {"type": "boolean_map", "params": {
                "true_values": ["1", "yes", "Y", "TRUE"],
                "false_values": ["0", "no", "N", "FALSE"],
            }}
        ])
        s = pl.Series("s", ["1", "0", "yes", "no", "TRUE", "FALSE"])
        result = engine.apply(s)
        assert result.to_list() == ["true", "false", "true", "false", "true", "false"]

    def test_regex_replace(self) -> None:
        engine = TransformationEngine([
            {"type": "regex_replace", "params": {"pattern": r"\s+", "replacement": "_"}}
        ])
        s = pl.Series("s", ["hello world", "foo   bar"])
        result = engine.apply(s)
        assert result.to_list() == ["hello_world", "foo_bar"]

    def test_chained_transformations(self) -> None:
        engine = TransformationEngine([
            {"type": "trim", "params": {}},
            {"type": "lowercase", "params": {}},
        ])
        s = pl.Series("s", ["  HELLO  ", " WORLD "])
        result = engine.apply(s)
        assert result.to_list() == ["hello", "world"]

    def test_empty_rules(self) -> None:
        engine = TransformationEngine([])
        s = pl.Series("s", ["abc", "def"])
        result = engine.apply(s)
        assert result.to_list() == ["abc", "def"]

    def test_apply_value_map_with_transformed_fixture(self) -> None:
        """Validate the Status value_map against the transformed fixture."""
        from migration_lens.connectors.csv import CsvConnector

        df = CsvConnector("tests/fixtures/transformed.csv").read()
        engine = TransformationEngine([
            {"type": "value_map", "params": {"A": "Active", "I": "Inactive", "P": "Pending"}}
        ])
        result = engine.apply(df["SourceStatus"])
        expected = df["ExpectedTargetStatus"].cast(pl.Utf8).to_list()
        assert result.to_list() == expected


class TestComparator:
    def _reconcile(
        self, src_data: dict[str, list[object]], tgt_data: dict[str, list[object]], key_fields: list[str]
    ) -> pl.DataFrame:
        src = pl.DataFrame(src_data)
        tgt = pl.DataFrame(tgt_data)
        src = KeyEngine(key_fields).add_key_column(src)
        tgt = KeyEngine(key_fields).add_key_column(tgt)
        return Reconciler().reconcile(src, tgt).matched

    def test_no_mismatches(self) -> None:
        matched = self._reconcile(
            {"id": ["1", "2"], "name": ["Alice", "Bob"]},
            {"id": ["1", "2"], "name": ["Alice", "Bob"]},
            key_fields=["id"],
        )
        comparator = Comparator([{"source": "name", "target": "name"}])
        mismatches = comparator.compare(matched)
        assert len(mismatches) == 0

    def test_detects_value_mismatch(self) -> None:
        matched = self._reconcile(
            {"id": ["1", "2"], "name": ["Alice", "Bob"]},
            {"id": ["1", "2"], "name": ["Alice", "WRONG"]},
            key_fields=["id"],
        )
        comparator = Comparator([{"source": "name", "target": "name"}])
        mismatches = comparator.compare(matched)
        assert len(mismatches) == 1
        assert mismatches[0].field == "name"
        assert mismatches[0].mismatch_type == "value_mismatch"

    def test_transformation_applied_before_comparison(self) -> None:
        """A → Active should produce no mismatch when target already has Active."""
        matched = self._reconcile(
            {"id": ["1"], "status": ["A"]},
            {"id": ["1"], "status": ["Active"]},
            key_fields=["id"],
        )
        field_mappings = [{
            "source": "status",
            "target": "status",
            "transformations": [
                {"type": "value_map", "params": {"A": "Active", "I": "Inactive"}}
            ],
        }]
        comparator = Comparator(field_mappings)
        mismatches = comparator.compare(matched)
        assert len(mismatches) == 0

    def test_full_fixture_with_status_transformation(self) -> None:
        """10 source rows all matched to 10 target rows — Status needs value_map."""
        from migration_lens.connectors.csv import CsvConnector

        src_df = CsvConnector("tests/fixtures/source.csv").read()
        tgt_df = CsvConnector("tests/fixtures/target.csv").read()
        key_fields = ["FirstName", "LastName", "DateOfBirth", "Phone"]
        src_df = KeyEngine(key_fields).add_key_column(src_df)
        tgt_df = KeyEngine(key_fields).add_key_column(tgt_df)
        matched = Reconciler().reconcile(src_df, tgt_df).matched

        field_mappings = [
            {"source": "FirstName", "target": "FirstName"},
            {"source": "LastName", "target": "LastName"},
            {"source": "DateOfBirth", "target": "DateOfBirth"},
            {"source": "Phone", "target": "Phone"},
            {"source": "Email", "target": "Email"},
            {
                "source": "Status",
                "target": "Status",
                "transformations": [
                    {"type": "value_map", "params": {"A": "Active", "I": "Inactive", "P": "Pending"}}
                ],
            },
        ]
        comparator = Comparator(field_mappings)
        mismatches = comparator.compare(matched)
        # With the value_map applied, all 10 matched records should have no mismatches
        assert len(mismatches) == 0, f"Unexpected mismatches: {mismatches}"

    def test_compare_field_utility(self) -> None:
        matched = self._reconcile(
            {"id": ["1", "2"], "val": ["foo", "bar"]},
            {"id": ["1", "2"], "val": ["foo", "BAR"]},
            key_fields=["id"],
        )
        comparator = Comparator([], case_sensitive=False)
        result = comparator.compare_field(matched, "val", "val_target")
        assert result.to_list() == [True, True]  # case-insensitive
