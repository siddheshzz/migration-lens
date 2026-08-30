"""Unit tests for the KeyEngine and DuplicateDetector."""
from __future__ import annotations

import polars as pl
import pytest

from migration_lens.engine.matcher import DuplicateDetector, KeyEngine


class TestKeyEngine:
    def test_add_key_column_single_field(self) -> None:
        df = pl.DataFrame({"id": ["1", "2", "3"], "name": ["Alice", "Bob", "Carol"]})
        engine = KeyEngine(["id"])
        result = engine.add_key_column(df)
        assert "__key__" in result.columns
        assert result["__key__"].to_list() == ["1", "2", "3"]

    def test_add_key_column_composite(self) -> None:
        df = pl.DataFrame({
            "FirstName": ["John", "Jane"],
            "LastName": ["Smith", "Doe"],
            "DOB": ["1985-04-10", "1990-03-22"],
        })
        engine = KeyEngine(["FirstName", "LastName", "DOB"])
        result = engine.add_key_column(df)
        assert result["__key__"][0] == "john|smith|1985-04-10"
        assert result["__key__"][1] == "jane|doe|1990-03-22"

    def test_add_key_column_normalizes_whitespace_and_case(self) -> None:
        df = pl.DataFrame({"id": ["  Hello  ", "WORLD"]})
        engine = KeyEngine(["id"])
        result = engine.add_key_column(df)
        assert result["__key__"].to_list() == ["hello", "world"]

    def test_add_key_column_custom_separator(self) -> None:
        df = pl.DataFrame({"a": ["x"], "b": ["y"]})
        engine = KeyEngine(["a", "b"], separator="::")
        result = engine.add_key_column(df)
        assert result["__key__"][0] == "x::y"

    def test_add_key_column_raises_on_missing_field(self) -> None:
        df = pl.DataFrame({"a": ["x"]})
        engine = KeyEngine(["a", "nonexistent"])
        with pytest.raises(ValueError, match="missing"):
            engine.add_key_column(df)

    def test_normalize_field(self) -> None:
        engine = KeyEngine(["col"])
        s = pl.Series("col", ["  Hello  ", "WORLD", "123"])
        result = engine.normalize_field(s)
        assert result.to_list() == ["hello", "world", "123"]

    def test_key_column_with_numeric_field(self) -> None:
        df = pl.DataFrame({"id": [1, 2, 3], "name": ["a", "b", "c"]})
        engine = KeyEngine(["id"])
        result = engine.add_key_column(df)
        assert result["__key__"].to_list() == ["1", "2", "3"]


class TestDuplicateDetector:
    def test_no_duplicates(self) -> None:
        df = pl.DataFrame({"__key__": ["a", "b", "c"], "val": [1, 2, 3]})
        detector = DuplicateDetector()
        assert not detector.has_duplicates(df)
        assert len(detector.find_duplicates(df)) == 0

    def test_has_duplicates(self) -> None:
        df = pl.DataFrame({"__key__": ["a", "b", "a"], "val": [1, 2, 3]})
        detector = DuplicateDetector()
        assert detector.has_duplicates(df)

    def test_find_duplicates_returns_correct_rows(self) -> None:
        df = pl.DataFrame({
            "__key__": ["a", "b", "a", "c"],
            "val": [1, 2, 3, 4],
        })
        detector = DuplicateDetector()
        dups = detector.find_duplicates(df)
        # Should contain 2 rows with key "a"
        assert len(dups) == 2
        assert set(dups["__key__"].to_list()) == {"a"}

    def test_find_duplicates_includes_count_column(self) -> None:
        df = pl.DataFrame({
            "__key__": ["x", "x", "x", "y"],
            "val": [1, 2, 3, 4],
        })
        detector = DuplicateDetector()
        dups = detector.find_duplicates(df)
        assert "__duplicate_count__" in dups.columns
        assert dups["__duplicate_count__"].unique().to_list() == [3]

    def test_find_duplicates_with_fixture(self) -> None:
        """Test with the duplicate fixture CSV."""
        from migration_lens.connectors.csv import CsvConnector

        connector = CsvConnector("tests/fixtures/duplicate.csv")
        df = connector.read()
        engine = KeyEngine(["FirstName", "LastName", "DateOfBirth", "Phone"])
        df = engine.add_key_column(df)

        detector = DuplicateDetector()
        assert detector.has_duplicates(df)
        dups = detector.find_duplicates(df)
        # John Smith and Alice Johnson each appear twice
        assert len(dups) == 4
