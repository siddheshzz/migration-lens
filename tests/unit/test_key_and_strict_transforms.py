"""Tests for key-field transformations and strict transformation rules."""

from __future__ import annotations

import polars as pl

from migration_lens.engine.comparator import Comparator
from migration_lens.engine.matcher import KeyEngine
from migration_lens.engine.reconciler import Reconciler
from migration_lens.engine.transformations import TransformationEngine

_DMY_TO_ISO = [{"type": "date_format", "params": {"from_format": "%d/%m/%Y", "to_format": "%Y-%m-%d"}}]


class TestKeyTransformations:
    def test_dates_in_different_formats_match_after_key_transform(self) -> None:
        src = pl.DataFrame({"Name": ["John"], "DOB": ["10/04/1985"]})
        tgt = pl.DataFrame({"Name": ["John"], "DOB": ["1985-04-10"]})
        src_k = KeyEngine(["Name", "DOB"], transformations={"DOB": _DMY_TO_ISO})
        tgt_k = KeyEngine(["Name", "DOB"])
        r = Reconciler().reconcile(src_k.add_key_column(src), tgt_k.add_key_column(tgt))
        assert r.matched_count == 1
        assert r.missing_count == 0 and r.extra_count == 0

    def test_key_transform_does_not_alter_original_column(self) -> None:
        src = pl.DataFrame({"DOB": ["10/04/1985"]})
        out = KeyEngine(["DOB"], transformations={"DOB": _DMY_TO_ISO}).add_key_column(src)
        assert out["DOB"][0] == "10/04/1985"
        assert out["__key__"][0] == "1985-04-10"


class TestStrictRules:
    def test_value_map_non_strict_passes_through(self) -> None:
        s = pl.Series(["A", "X"])
        out = TransformationEngine([{"type": "value_map", "params": {"A": "Active"}}]).apply(s)
        assert out.to_list() == ["Active", "X"]

    def test_value_map_strict_nulls_unmapped(self) -> None:
        s = pl.Series(["A", "X", None])
        out = TransformationEngine(
            [{"type": "value_map", "params": {"A": "Active"}, "strict": True}]
        ).apply(s)
        assert out.to_list() == ["Active", None, None]

    def test_non_strict_bad_date_keeps_original_text(self) -> None:
        out = TransformationEngine(_DMY_TO_ISO).apply(pl.Series(["31/02/2020", "10/04/1985"]))
        assert out.to_list() == ["31/02/2020", "1985-04-10"]

    def test_comparator_reports_transform_failed(self) -> None:
        matched = pl.DataFrame({
            "__key__": ["k1", "k2"],
            "Status": ["A", "Z"],
            "Status_target": ["Active", None],
        })
        cmp = Comparator([{
            "source": "Status",
            "target": "Status",
            "transformations": [{"type": "value_map", "params": {"A": "Active"}, "strict": True}],
        }])
        mm = cmp.compare(matched)
        assert len(mm) == 1
        assert mm[0].key == "k2"
        assert mm[0].mismatch_type == "transform_failed"


def test_yaml_config_end_to_end(tmp_path) -> None:
    from migration_lens.engine.orchestrator import ValidationOrchestrator, load_config

    (tmp_path / "s.csv").write_text("Name,DOB,Phone,Status\nJohn,10/04/1985,,A\nJane,01/01/1990,99,Q\n")
    (tmp_path / "t.csv").write_text("Name,DOB,Phone,Status\nJohn,1985-04-10,,Active\nJane,1990-01-01,99,\n")
    (tmp_path / "c.yaml").write_text(
        """
name: E2E
source: {type: csv, path: s.csv}
target: {type: csv, path: t.csv}
key:
  columns: [Name, DOB, Phone]
  source_transformations:
    DOB:
      - {type: date_format, params: {from_format: "%d/%m/%Y", to_format: "%Y-%m-%d"}}
fields:
  - {source: Status, target: Status}
transformations:
  Status: {values: {A: Active, I: Inactive}, strict: true}
"""
    )
    result = ValidationOrchestrator(load_config(tmp_path / "c.yaml")).run()
    s = result.summary
    assert s.matched_count == 2
    assert s.missing_count == 0 and s.extra_count == 0
    assert [m.mismatch_type for m in result.field_mismatches] == ["transform_failed"]
