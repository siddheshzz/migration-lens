"""
LoadFileBuilder — turns *approved* mappings into a load-ready file.

Input: the raw source DataFrame and the list of approved mappings.
Output:

* ``load``    — one column per target field, values transformed, ready for a
  Salesforce Bulk API upsert (or Data Loader).
* ``rejects`` — the original source rows that could not be loaded, each with
  a ``__reject_reason__`` explaining which rule stopped it.

A row is rejected when a strict transformation could not convert one of its
values (unmapped picklist value, unparseable date) or when a field marked
``required`` ends up empty. Nothing is silently guessed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import polars as pl

from migration_lens.engine.transformations import TransformationEngine

REJECT_REASON = "__reject_reason__"


@dataclass
class LoadFileResult:
    load: pl.DataFrame
    rejects: pl.DataFrame

    @property
    def loaded_count(self) -> int:
        return len(self.load)

    @property
    def rejected_count(self) -> int:
        return len(self.rejects)


def _rules(mapping: dict[str, Any]) -> list[dict[str, object]]:
    t = mapping.get("transform")
    if not t:
        return []
    return [{"type": t["type"], "params": t.get("params", {}), "strict": bool(t.get("strict", False))}]


def build_load_file(
    source: pl.DataFrame,
    mappings: list[dict[str, Any]],
    required: list[str] | None = None,
) -> LoadFileResult:
    """Apply approved *mappings* to *source*; split into load and reject rows.

    Parameters
    ----------
    source:
        Raw source data (read as text so leading zeros survive).
    mappings:
        Dicts with ``source``, ``target``, optional ``transform``
        (``{type, params, strict}``) and optional ``default`` value. Only
        entries with ``status == "approved"`` are used.
    required:
        Target fields that must be non-empty for a row to load.
    """
    required = required or []
    approved = [m for m in mappings if m.get("status") == "approved"]

    out_cols: dict[str, pl.Series] = {}
    reasons: list[pl.Series] = []

    for m in approved:
        target = str(m["target"])
        src = m.get("source")
        if src:
            raw = source[str(src)].cast(pl.Utf8)
            blank = raw.is_null() | (raw.str.strip_chars() == "")
            raw = pl.Series(target, raw.to_list(), dtype=pl.Utf8).set(blank, None)
            rules = _rules(m)
            value = TransformationEngine(rules).apply(raw) if rules else raw.str.strip_chars()
            failed = raw.is_not_null() & value.is_null()
            reasons.append(
                pl.select(
                    pl.when(pl.lit(failed))
                    .then(pl.format("{}: value '{}' could not be converted", pl.lit(target), pl.lit(raw)))
                    .otherwise(pl.lit(None, dtype=pl.Utf8))
                ).to_series()
            )
        else:
            value = pl.Series(target, [m.get("default")] * len(source), dtype=pl.Utf8)
        if m.get("default") not in (None, "") and src:
            value = value.fill_null(str(m["default"]))
        out_cols[target] = value.alias(target)

    load_all = pl.DataFrame(list(out_cols.values())) if out_cols else pl.DataFrame()

    for field_name in required:
        if field_name in load_all.columns:
            missing = load_all[field_name].is_null()
            reasons.append(
                pl.select(
                    pl.when(pl.lit(missing))
                    .then(pl.lit(f"{field_name}: required but empty"))
                    .otherwise(pl.lit(None, dtype=pl.Utf8))
                ).to_series()
            )

    if reasons:
        frame = pl.DataFrame({f"r{i}": r for i, r in enumerate(reasons)})
        reason = frame.select(
            pl.concat_str(pl.all(), separator="; ", ignore_nulls=True).alias("r")
        )["r"]
        reason = reason.set(reason == "", None)
    else:
        reason = pl.Series([None] * len(source), dtype=pl.Utf8)

    bad = reason.is_not_null()
    load = load_all.filter(~bad) if len(load_all.columns) else load_all
    rejects = source.with_columns(reason.alias(REJECT_REASON)).filter(bad)
    return LoadFileResult(load=load, rejects=rejects)
