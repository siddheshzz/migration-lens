"""Unit tests for the mapping suggestion engine and the load-file builder."""

from __future__ import annotations

import polars as pl

from migration_lens.engine.suggest import (
    detect_date_format,
    name_similarity,
    suggest_mappings,
    suggest_value_map,
)
from migration_lens.engine.transformer import REJECT_REASON, build_load_file


def test_name_similarity_levels() -> None:
    assert name_similarity("First_Name", "FirstName")[0] == 1.0
    assert name_similarity("DOB", "Birthdate")[0] == 0.9
    assert name_similarity("City", "MailingCity")[0] >= 0.8
    assert name_similarity("Fax", "Email")[0] < 0.5


def test_detect_date_format_disambiguates_day_first() -> None:
    assert detect_date_format(["13/04/1985", "01/12/1990"]) == "%d/%m/%Y"
    assert detect_date_format(["1985-04-13"]) == "%Y-%m-%d"
    assert detect_date_format(["hello"]) is None


def test_value_map_prefix_and_unmapped() -> None:
    mapping, unmapped = suggest_value_map(["A", "I", "Z"], ["Active", "Inactive"])
    assert mapping == {"A": "Active", "I": "Inactive"}
    assert unmapped == ["Z"]


def test_suggest_never_auto_approves() -> None:
    src = pl.DataFrame({"Email_Address": ["a@x.in", "b@x.in"], "Junk": ["1", "2"]})
    tgt = pl.DataFrame({"Email": ["a@x.in", "b@x.in"], "Region__c": ["W", "W"]})
    r = suggest_mappings(src, tgt)
    by_t = {m.target: m for m in r.mappings}
    assert by_t["Email"].source == "Email_Address"
    assert by_t["Region__c"].source is None
    assert {m.status for m in r.mappings} == {"suggested"}


def test_build_load_file_rejects_with_reasons() -> None:
    src = pl.DataFrame({"S": ["A", "X", "I"], "N": ["n1", "n2", None]})
    mappings = [
        {"source": "S", "target": "Status__c", "status": "approved",
         "transform": {"type": "value_map", "params": {"A": "Active", "I": "Inactive"}, "strict": True}},
        {"source": "N", "target": "LastName", "status": "approved"},
        {"source": None, "target": "Region__c", "status": "approved", "default": "West"},
        {"source": "N", "target": "Ignored", "status": "rejected"},
    ]
    r = build_load_file(src, mappings, required=["LastName"])
    assert r.load.columns == ["Status__c", "LastName", "Region__c"]
    assert r.load.to_dicts() == [{"Status__c": "Active", "LastName": "n1", "Region__c": "West"}]
    reasons = r.rejects[REJECT_REASON].to_list()
    assert "Status__c: value 'X' could not be converted" in reasons[0]
    assert reasons[1] == "LastName: required but empty"
