"""Unit tests for the Reconciler."""
from __future__ import annotations

import polars as pl

from migration_lens.engine.matcher import KeyEngine
from migration_lens.engine.reconciler import Reconciler


class TestReconciler:
    def _make_df(self, keys: list[str]) -> pl.DataFrame:
        return pl.DataFrame({"__key__": keys, "val": range(len(keys))})

    def test_all_matched(self) -> None:
        source = self._make_df(["a", "b", "c"])
        target = self._make_df(["a", "b", "c"])
        result = Reconciler().reconcile(source, target)
        assert result.matched_count == 3
        assert result.missing_count == 0
        assert result.extra_count == 0

    def test_missing_records(self) -> None:
        source = self._make_df(["a", "b", "c"])
        target = self._make_df(["a", "b"])
        result = Reconciler().reconcile(source, target)
        assert result.matched_count == 2
        assert result.missing_count == 1
        assert result.missing["__key__"].to_list() == ["c"]
        assert result.extra_count == 0

    def test_extra_records(self) -> None:
        source = self._make_df(["a", "b"])
        target = self._make_df(["a", "b", "c"])
        result = Reconciler().reconcile(source, target)
        assert result.matched_count == 2
        assert result.missing_count == 0
        assert result.extra_count == 1
        assert result.extra["__key__"].to_list() == ["c"]

    def test_completely_disjoint(self) -> None:
        source = self._make_df(["a", "b"])
        target = self._make_df(["c", "d"])
        result = Reconciler().reconcile(source, target)
        assert result.matched_count == 0
        assert result.missing_count == 2
        assert result.extra_count == 2

    def test_row_order_independence(self) -> None:
        """Source row 0 matches target row 9 — row order must not matter."""
        source = pl.DataFrame({
            "__key__": ["a", "b", "c"],
            "name": ["Alice", "Bob", "Carol"],
        })
        # target has reversed order
        target = pl.DataFrame({
            "__key__": ["c", "b", "a"],
            "name": ["Carol", "Bob", "Alice"],
        })
        result = Reconciler().reconcile(source, target)
        assert result.matched_count == 3
        assert result.missing_count == 0
        assert result.extra_count == 0

    def test_source_and_target_counts(self) -> None:
        source = self._make_df(["a", "b", "c"])
        target = self._make_df(["b", "c", "d", "e"])
        result = Reconciler().reconcile(source, target)
        assert result.source_count == 3
        assert result.target_count == 4
        assert result.matched_count == 2
        assert result.missing_count == 1
        assert result.extra_count == 2

    def test_reconcile_with_fixture_files(self) -> None:
        """Reconcile source.csv vs missing.csv — Grace and Henry are absent."""
        from migration_lens.connectors.csv import CsvConnector

        src_df = CsvConnector("tests/fixtures/source.csv").read()
        tgt_df = CsvConnector("tests/fixtures/missing.csv").read()

        key_fields = ["FirstName", "LastName", "DateOfBirth", "Phone"]
        src_df = KeyEngine(key_fields).add_key_column(src_df)
        tgt_df = KeyEngine(key_fields).add_key_column(tgt_df)

        result = Reconciler().reconcile(src_df, tgt_df)
        assert result.source_count == 10
        assert result.target_count == 8  # missing.csv has 8 rows
        assert result.matched_count == 8
        assert result.missing_count == 2
        assert result.extra_count == 0


class TestNullKeyHandling:
    """Records with blank key parts must never vanish from the counts."""

    def _run(self, src: pl.DataFrame, tgt: pl.DataFrame, fields: list[str]):
        k = KeyEngine(fields)
        return Reconciler().reconcile(k.add_key_column(src), k.add_key_column(tgt))

    def test_partial_null_key_still_matches(self) -> None:
        src = pl.DataFrame({"F": ["a", "b", "c"], "P": ["1", None, "3"]})
        tgt = pl.DataFrame({"F": ["a", "b", "c"], "P": ["1", None, "3"]})
        r = self._run(src, tgt, ["F", "P"])
        assert r.matched_count == 3
        assert r.missing_count == 0 and r.extra_count == 0

    def test_fully_null_key_reported_as_missing_and_extra(self) -> None:
        src = pl.DataFrame({"F": ["a", None], "P": ["1", None]})
        tgt = pl.DataFrame({"F": ["a", None], "P": ["1", None]})
        r = self._run(src, tgt, ["F", "P"])
        assert r.matched_count == 1
        assert r.missing_count == 1
        assert r.extra_count == 1

    def test_counts_always_add_up(self) -> None:
        src = pl.DataFrame({"F": ["a", "b", None, "d"], "P": [None, "2", None, "4"]})
        tgt = pl.DataFrame({"F": ["a", "x", None], "P": [None, "9", None]})
        r = self._run(src, tgt, ["F", "P"])
        assert r.matched_count + r.missing_count == r.source_count
        assert r.matched_count + r.extra_count == r.target_count

    def test_null_part_does_not_collide_with_literal_text(self) -> None:
        k = KeyEngine(["F", "P"])
        df = k.add_key_column(pl.DataFrame({"F": ["a"], "P": [None]}))
        assert df["__key__"][0] == "a|"
