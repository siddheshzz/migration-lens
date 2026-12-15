"""
Mapping suggestion engine — proposes, never decides.

Given a source dataset (old system export) and a target dataset (new org
export or template), this module:

* profiles every column (fill rate, distinct values, samples, detected shape),
* suggests a source → target column mapping with a confidence score and a
  plain-language reason,
* suggests a transformation when the two sides are shaped differently
  (date formats, phone prefixes, picklist value maps),
* suggests a match key for reconciliation.

Everything here is deterministic (name similarity, synonyms, value overlap).
Suggestions start with status ``"suggested"``; only a human moves them to
``"approved"`` or ``"rejected"``.
"""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from difflib import SequenceMatcher
from typing import Any

import polars as pl

from migration_lens.engine.transformations import TransformationEngine

_SAMPLE_LIMIT = 2000
_PICKLIST_MAX_DISTINCT = 25

_DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y"]

_SYNONYM_GROUPS: list[set[str]] = [
    {"mobile", "mobileno", "mobilenumber", "mobilephone", "cell", "cellphone"},
    {"phone", "phoneno", "phonenumber", "telephone", "tel"},
    {"dob", "dateofbirth", "birthdate", "birthday"},
    {"email", "emailaddress", "mail", "emailid"},
    {"id", "legacyid", "externalid", "oldid", "sourceid", "recordid"},
    {"zip", "zipcode", "postalcode", "pincode", "postcode"},
    {"firstname", "fname", "givenname"},
    {"lastname", "lname", "surname", "familyname"},
    {"company", "accountname", "organisation", "organization"},
]


# ---------------------------------------------------------------------------
# Data structures
# ---------------------------------------------------------------------------


@dataclass
class ColumnProfile:
    name: str
    fill_rate: float
    distinct: int
    unique: bool
    samples: list[str]
    shape: str  # "date:<fmt>" | "phone10" | "phone+91" | "picklist" | "text"


@dataclass
class TransformSuggestion:
    type: str
    params: dict[str, Any]
    strict: bool = False
    label: str = ""
    unmapped_values: list[str] = field(default_factory=list)


@dataclass
class MappingSuggestion:
    source: str | None
    target: str
    confidence: float
    reason: str
    status: str = "suggested"
    transform: TransformSuggestion | None = None
    source_samples: list[str] = field(default_factory=list)
    target_samples: list[str] = field(default_factory=list)


@dataclass
class KeySuggestion:
    source_fields: list[str]
    target_fields: list[str]
    reason: str


@dataclass
class SuggestionResult:
    mappings: list[MappingSuggestion]
    key: KeySuggestion | None
    unmapped_source: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


# ---------------------------------------------------------------------------
# Profiling
# ---------------------------------------------------------------------------


def _as_text(series: pl.Series) -> pl.Series:
    return series.cast(pl.Utf8).str.strip_chars()


def _non_empty(series: pl.Series) -> pl.Series:
    s = _as_text(series)
    return s.filter(s.is_not_null() & (s != ""))


def human_date_format(fmt: str) -> str:
    """``%d/%m/%Y`` → ``DD/MM/YYYY`` for people reading the UI."""
    return fmt.replace("%d", "DD").replace("%m", "MM").replace("%Y", "YYYY")


def detect_date_format(values: list[str]) -> str | None:
    """Return the strptime format that parses (nearly) every value, if any."""
    if not values:
        return None
    best: tuple[float, str | None] = (0.0, None)
    for fmt in _DATE_FORMATS:
        ok = 0
        for v in values:
            try:
                datetime.strptime(v, fmt)
                ok += 1
            except ValueError:
                pass
        rate = ok / len(values)
        if rate > best[0]:
            best = (rate, fmt)
    return best[1] if best[0] >= 0.95 else None


def _detect_shape(values: list[str], distinct: int, total: int) -> str:
    if not values:
        return "empty"
    fmt = detect_date_format(values[:200])
    if fmt:
        return f"date:{fmt}"
    if all(re.fullmatch(r"\d{10}", v) for v in values[:200]):
        return "phone10"
    if all(re.fullmatch(r"\+91[ -]?\d{10}", v) for v in values[:200]):
        return "phone+91"
    if distinct <= _PICKLIST_MAX_DISTINCT and total >= 3 * distinct:
        return "picklist"
    return "text"


def profile_column(series: pl.Series) -> ColumnProfile:
    total = len(series)
    values = _non_empty(series)
    distinct_vals = values.unique(maintain_order=True)
    sample_vals = values.head(_SAMPLE_LIMIT).to_list()
    shape = _detect_shape([str(v) for v in sample_vals], len(distinct_vals), len(values))
    # Picklists keep every value so a reviewer can choose from them.
    n_samples = _PICKLIST_MAX_DISTINCT if shape == "picklist" else 5
    return ColumnProfile(
        name=series.name,
        fill_rate=round(len(values) / total, 4) if total else 0.0,
        distinct=len(distinct_vals),
        unique=total > 0 and len(values) == total and len(distinct_vals) == total,
        samples=[str(v) for v in distinct_vals.head(n_samples).to_list()],
        shape=shape,
    )


def profile(df: pl.DataFrame) -> list[ColumnProfile]:
    """Profile every column of *df*."""
    return [profile_column(df[c]) for c in df.columns]


# ---------------------------------------------------------------------------
# Scoring helpers
# ---------------------------------------------------------------------------


def normalize_name(name: str) -> str:
    n = name.lower()
    n = re.sub(r"__c$", "", n)
    return re.sub(r"[^a-z0-9]", "", n)


def name_similarity(a: str, b: str) -> tuple[float, str]:
    """Score two column names in [0, 1] and explain why."""
    na, nb = normalize_name(a), normalize_name(b)
    if not na or not nb:
        return 0.0, ""
    if na == nb:
        return 1.0, "same name"
    for group in _SYNONYM_GROUPS:
        if na in group and nb in group:
            return 0.9, "known synonym"
    shorter, longer = sorted((na, nb), key=len)
    if len(shorter) >= 3 and shorter in longer:
        return 0.82, f"'{shorter}' is part of the other name"
    return round(SequenceMatcher(None, na, nb).ratio(), 3), "similar name"


def _value_set(series: pl.Series) -> set[str]:
    return {str(v).lower() for v in _non_empty(series).head(_SAMPLE_LIMIT).unique().to_list()}


def value_overlap(a: pl.Series, b: pl.Series) -> float:
    sa, sb = _value_set(a), _value_set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def suggest_value_map(source_vals: list[str], target_vals: list[str]) -> tuple[dict[str, str], list[str]]:
    """Pair picklist values: exact (case-insensitive), then prefix, then contains."""
    mapping: dict[str, str] = {}
    unmapped: list[str] = []
    lower_targets = {t.lower(): t for t in target_vals}
    for s in source_vals:
        sl = s.lower()
        if sl in lower_targets:
            mapping[s] = lower_targets[sl]
            continue
        prefix = [t for t in target_vals if t.lower().startswith(sl)]
        if len(prefix) == 1:
            mapping[s] = prefix[0]
            continue
        contains = [t for t in target_vals if sl in t.lower()]
        if len(contains) == 1:
            mapping[s] = contains[0]
            continue
        unmapped.append(s)
    return mapping, unmapped


def suggest_transform(
    src: ColumnProfile, tgt: ColumnProfile, src_series: pl.Series, tgt_series: pl.Series
) -> TransformSuggestion | None:
    """Propose a transformation when source and target are shaped differently."""
    if src.shape.startswith("date:") and tgt.shape.startswith("date:") and src.shape != tgt.shape:
        f_from, f_to = src.shape[5:], tgt.shape[5:]
        return TransformSuggestion(
            type="date_format",
            params={"from_format": f_from, "to_format": f_to},
            strict=True,
            label=f"Date {human_date_format(f_from)} → {human_date_format(f_to)}",
        )
    if src.shape == "phone10" and tgt.shape == "phone+91":
        sep = " " if any(" " in s for s in tgt.samples) else ""
        return TransformSuggestion(
            type="regex_replace",
            params={"pattern": r"^(\d{10})$", "replacement": f"+91{sep}$1"},
            label=f"Add +91{sep and ' '}prefix",
        )
    if tgt.shape == "picklist" and src.distinct <= _PICKLIST_MAX_DISTINCT:
        s_vals = [str(v) for v in _non_empty(src_series).unique(maintain_order=True).to_list()]
        t_vals = [str(v) for v in _non_empty(tgt_series).unique(maintain_order=True).to_list()]
        if set(s_vals) <= set(t_vals):
            return None
        mapping, unmapped = suggest_value_map(s_vals, t_vals)
        return TransformSuggestion(
            type="value_map",
            params=mapping,
            strict=True,
            label=f"Value map · {len(mapping)} of {len(s_vals)} values matched",
            unmapped_values=unmapped,
        )
    return None


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------


def suggest_mappings(source: pl.DataFrame, target: pl.DataFrame) -> SuggestionResult:
    """Suggest a one-to-one mapping from *source* columns onto *target* columns."""
    src_prof = {p.name: p for p in profile(source)}
    tgt_prof = {p.name: p for p in profile(target)}

    candidates: list[tuple[float, str, str, str]] = []
    for t in target.columns:
        for s in source.columns:
            name_score, why = name_similarity(s, t)
            overlap = value_overlap(source[s], target[t])
            score = 0.75 * name_score + 0.25 * overlap
            if overlap >= 0.9 and name_score < 0.9:
                score = max(score, 0.6 + 0.35 * overlap)
                why = f"{round(overlap * 100)}% of values match" + (f", {why}" if name_score > 0.5 else "")
            elif overlap >= 0.5:
                why = f"{why} + {round(overlap * 100)}% value overlap"
            if score >= 0.5:
                candidates.append((round(score, 3), s, t, why))

    # Greedy one-to-one assignment, best scores first.
    candidates.sort(key=lambda c: c[0], reverse=True)
    used_src: set[str] = set()
    chosen: dict[str, MappingSuggestion] = {}
    for score, s, t, why in candidates:
        if s in used_src or t in chosen:
            continue
        used_src.add(s)
        transform = suggest_transform(src_prof[s], tgt_prof[t], source[s], target[t])
        if transform is not None:
            converted = TransformationEngine(
                [{"type": transform.type, "params": transform.params, "strict": transform.strict}]
            ).apply(source[s])
            after = value_overlap(converted, target[t])
            if after > 0:
                name_score, _ = name_similarity(s, t)
                score = round(max(score, 0.75 * name_score + 0.25 * after), 3)
                why = f"{why} · {round(after * 100)}% match after transform"
        chosen[t] = MappingSuggestion(
            source=s,
            target=t,
            confidence=score,
            reason=why,
            transform=transform,
            source_samples=src_prof[s].samples,
            target_samples=tgt_prof[t].samples,
        )

    mappings: list[MappingSuggestion] = []
    for t in target.columns:
        if t in chosen:
            mappings.append(chosen[t])
        else:
            mappings.append(
                MappingSuggestion(
                    source=None,
                    target=t,
                    confidence=0.0,
                    reason="No source column looks like this field",
                    target_samples=tgt_prof[t].samples,
                )
            )

    key = _suggest_key(source, target, mappings, src_prof)
    unmapped_source = [s for s in source.columns if s not in used_src]
    return SuggestionResult(mappings=mappings, key=key, unmapped_source=unmapped_source)


def _suggest_key(
    source: pl.DataFrame,
    target: pl.DataFrame,
    mappings: list[MappingSuggestion],
    src_prof: dict[str, ColumnProfile],
) -> KeySuggestion | None:
    best: tuple[float, MappingSuggestion] | None = None
    for m in mappings:
        if m.source is None or m.transform is not None or not src_prof[m.source].unique:
            continue
        overlap = value_overlap(source[m.source], target[m.target])
        idish = 0.1 if "id" in normalize_name(m.target) else 0.0
        score = overlap + idish
        if overlap >= 0.8 and (best is None or score > best[0]):
            best = (score, m)
    if best is None:
        return None
    m = best[1]
    return KeySuggestion(
        source_fields=[m.source or ""],
        target_fields=[m.target],
        reason=f"'{m.source}' is unique in the source and its values appear in '{m.target}'",
    )
