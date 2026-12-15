"""
ValidationOrchestrator — wires all engine components together into a single run.

This is the single public entry point for the deterministic engine.
It loads data, builds keys, detects duplicates, reconciles records,
compares fields, and returns a structured :class:`ValidationResult`.

No AI logic. No report writing. Just the deterministic engine.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from migration_lens.connectors.base import ConnectorFactory
from migration_lens.connectors.csv import CsvConnector  # noqa: F401 — registers csv/tsv
from migration_lens.connectors.parquet import ParquetConnector  # noqa: F401 — registers parquet
from migration_lens.connectors.salesforce import SalesforceConnector  # noqa: F401 — registers salesforce
from migration_lens.connectors.sql import SqlConnector  # noqa: F401 — registers sql dialects
from migration_lens.connectors.xlsx import XlsxConnector  # noqa: F401 — registers xlsx/excel
from migration_lens.engine.comparator import Comparator
from migration_lens.engine.matcher import DuplicateDetector, KeyEngine
from migration_lens.engine.reconciler import Reconciler
from migration_lens.engine.relationship import RelationshipValidator
from migration_lens.models.config import MigrationConfig, QualityRuleConfig
from migration_lens.models.results import ValidationResult, ValidationSummary
from migration_lens.quality.rules import QualityEngine

try:
    from importlib.metadata import version

    _ENGINE_VERSION = version("migration-lens")
except Exception:
    _ENGINE_VERSION = "0.1.0"


def load_config(path: str | Path) -> MigrationConfig:
    """Parse and validate a YAML configuration file into a :class:`MigrationConfig`.

    Parameters
    ----------
    path:
        Path to the YAML configuration file.

    Returns
    -------
    MigrationConfig
        Validated configuration object.

    Raises
    ------
    ValueError
        If the YAML does not match the expected schema.
    FileNotFoundError
        If *path* does not exist.
    """
    config_path = Path(path)
    with config_path.open("r", encoding="utf-8") as fh:
        raw: dict[str, Any] = yaml.safe_load(fh)

    # Normalise the YAML schema produced by configs/examples/*.yaml
    # into the Pydantic MigrationConfig shape.
    normalised = _normalise_config(raw, config_path.parent)
    return MigrationConfig.model_validate(normalised)


def _normalise_config(raw: dict[str, Any], base_dir: Path) -> dict[str, Any]:
    """Map the user-facing YAML structure to the Pydantic model structure.

    The YAML files use a slightly different structure from the Pydantic models
    to keep them human-friendly. This function bridges the gap without changing
    either the YAML format or the Pydantic model.
    """
    normalised: dict[str, Any] = dict(raw)

    # --- source / target path resolution ---
    for side in ("source", "target"):
        if side in normalised and isinstance(normalised[side], dict):
            cfg = dict(normalised[side])
            if "path" in cfg:
                p = Path(cfg["path"])
                if not p.is_absolute() and not p.exists():
                    resolved = base_dir / p
                    cfg["path"] = str(resolved)
            normalised[side] = cfg

    # --- key: support both {source_fields:...} and {columns:...} shapes ---
    if "key" in normalised and isinstance(normalised["key"], dict):
        key = dict(normalised["key"])
        if "columns" in key and "source_fields" not in key:
            key["source_fields"] = key.pop("columns")
        # Remove unsupported fields (e.g. "type: composite")
        key.pop("type", None)
        normalised["key"] = key

    # --- fields → field_mappings ---
    if "fields" in normalised and "field_mappings" not in normalised:
        fields = normalised.pop("fields")
        # fields is a list of {source, target} dicts
        field_mappings = []
        top_transforms: dict[str, Any] = normalised.pop("transformations", {}) or {}

        for f in fields:
            fm: dict[str, Any] = dict(f)
            col_name = fm.get("source", "")
            # Attach any top-level transformations that apply to this column
            if col_name in top_transforms:
                mapping = top_transforms[col_name]
                if isinstance(mapping, dict):
                    # Shorthand forms:
                    #   Status: {A: Active, I: Inactive}
                    #   Status: {values: {A: Active}, strict: true}
                    if "values" in mapping and isinstance(mapping["values"], dict):
                        fm["transformations"] = [{
                            "type": "value_map",
                            "params": mapping["values"],
                            "strict": bool(mapping.get("strict", False)),
                        }]
                    else:
                        fm["transformations"] = [
                            {"type": "value_map", "params": mapping}
                        ]
            field_mappings.append(fm)

        normalised["field_mappings"] = field_mappings
    elif "transformations" in normalised:
        # If field_mappings already present, attach transformations to matching entries
        normalised.pop("transformations", None)

    # --- quality: normalise into QualityRuleConfig-compatible dict ---
    if "quality" in normalised and isinstance(normalised["quality"], dict):
        raw_quality = normalised["quality"]
        q: dict[str, object] = {}
        q["required_fields"] = raw_quality.get("required_fields", [])
        q["unique_fields"] = raw_quality.get("unique_fields", [])
        q["detect_encoding_anomalies"] = raw_quality.get(
            "detect_encoding_anomalies", False
        )
        q["format_rules"] = raw_quality.get("format_rules", {})
        normalised["quality"] = q

    # --- relationships: normalise list of relationship rule dicts ---
    if "relationships" in normalised and isinstance(normalised["relationships"], list):
        normalised_rels = []
        for rel in normalised["relationships"]:
            if not isinstance(rel, dict):
                continue
            r: dict[str, object] = {
                "name": rel.get("name", ""),
                "foreign_key": rel.get("foreign_key", ""),
                "reference_dataset": rel.get("references", {}).get("dataset", "")
                if isinstance(rel.get("references"), dict)
                else rel.get("reference_dataset", ""),
                "reference_column": rel.get("references", {}).get("column", "Id")
                if isinstance(rel.get("references"), dict)
                else rel.get("reference_column", "Id"),
                "severity": rel.get("severity", rel.get("on_missing", "error")),
                "on_missing": rel.get("on_missing", rel.get("severity", "error")),
            }
            normalised_rels.append(r)
        normalised["relationships"] = normalised_rels

    # --- strip unsupported top-level keys ---
    for key in ("description", "output"):
        normalised.pop(key, None)

    return normalised


class ValidationOrchestrator:
    """Orchestrate a full deterministic validation run.

    Parameters
    ----------
    config:
        Validated :class:`MigrationConfig`.
    reference_datasets:
        Optional mapping of dataset name → pre-loaded Polars DataFrame used for
        relationship validation. Keys must match ``reference_dataset`` values in
        ``config.relationships``. Defaults to an empty dict (no relationship checks).
    """

    def __init__(
        self,
        config: MigrationConfig,
        reference_datasets: dict[str, Any] | None = None,
    ) -> None:
        self.config = config
        self._reference_datasets: dict[str, Any] = reference_datasets or {}

    def run(self) -> ValidationResult:
        """Execute the full validation pipeline and return structured results.

        Returns
        -------
        ValidationResult
            Complete results including summary, mismatches, missing/extra records.
        """
        started_at = datetime.now(UTC)
        run_id = str(uuid.uuid4())
        cfg = self.config

        # --- Load source and target data ---
        source_df = self._load(cfg.source.type, cfg.source.path, cfg.source.options)
        target_df = self._load(cfg.target.type, cfg.target.path, cfg.target.options)

        # --- Trim whitespace if configured ---
        if cfg.trim_whitespace:
            source_df = self._trim_all_strings(source_df)
            target_df = self._trim_all_strings(target_df)

        # --- Build composite key columns ---
        source_fields = cfg.key.source_fields
        target_fields = cfg.key.target_fields or source_fields
        separator = cfg.key.separator

        def _rules(by_field: dict[str, Any]) -> dict[str, list[dict[str, object]]]:
            return {f: [r.model_dump(mode="json") for r in rs] for f, rs in by_field.items()}

        src_engine = KeyEngine(
            source_fields, separator, _rules(cfg.key.source_transformations)
        )
        tgt_engine = KeyEngine(
            target_fields, separator, _rules(cfg.key.target_transformations)
        )

        source_df = src_engine.add_key_column(source_df)
        target_df = tgt_engine.add_key_column(target_df)

        # --- Duplicate detection ---
        detector = DuplicateDetector()
        dup_source = detector.find_duplicates(source_df)
        dup_target = detector.find_duplicates(target_df)

        # --- Reconcile ---
        reconciler = Reconciler()
        rec_result = reconciler.reconcile(source_df, target_df)
        rec_result.duplicate_keys_source = dup_source
        rec_result.duplicate_keys_target = dup_target

        # --- Field comparison ---
        field_mappings: list[dict[str, Any]] = []
        for fm in cfg.field_mappings:
            field_mappings.append(fm.model_dump())

        comparator = Comparator(
            field_mappings=field_mappings,
            case_sensitive=True,
            ignore_whitespace=cfg.trim_whitespace,
        )
        mismatches = comparator.compare(rec_result.matched)

        # --- Quality checks ---
        qcfg: QualityRuleConfig = cfg.quality
        quality_engine = QualityEngine(
            required_fields=qcfg.required_fields,
            unique_fields=qcfg.unique_fields,
            detect_encoding_anomalies=qcfg.detect_encoding_anomalies,
            format_rules=qcfg.format_rules,
        )
        quality_issues = quality_engine.run(target_df)
        quality_issue_dicts = [
            {
                "rule_type": qi.rule_type,
                "column": qi.column,
                "description": qi.description,
                "affected_count": qi.affected_count,
                "sample_values": qi.sample_values,
                "severity": qi.severity,
            }
            for qi in quality_issues
        ]

        # --- Relationship validation ---
        # Phase 6: relationships require pre-loaded reference DataFrames.
        # The orchestrator supports in-config reference datasets via the
        # reference_datasets dict injected via constructor override.
        # Default: no reference datasets provided → no relationship issues.
        rel_issues: list[dict[str, object]] = []
        if cfg.relationships:
            rel_rules = [r.model_dump() for r in cfg.relationships]
            rel_validator = RelationshipValidator(rel_rules)
            # Build reference datasets from any pre-loaded data (Phase 6+)
            reference_datasets: dict[str, Any] = getattr(self, "_reference_datasets", {})
            for ri in rel_validator.run_all(target_df, reference_datasets):
                rel_issues.append({
                    "rule_name": ri.rule_name,
                    "foreign_key": ri.foreign_key,
                    "reference_column": ri.reference_column,
                    "orphan_count": ri.orphan_count,
                    "sample_values": ri.sample_values,
                    "severity": ri.severity,
                })

        # --- Assemble summary ---
        passed = (
            rec_result.missing_count == 0
            and rec_result.extra_count == 0
            and len(mismatches) == 0
            and len(quality_issues) == 0
            and len(rel_issues) == 0
        )
        summary = ValidationSummary(
            source_count=rec_result.source_count,
            target_count=rec_result.target_count,
            matched_count=rec_result.matched_count,
            missing_count=rec_result.missing_count,
            extra_count=rec_result.extra_count,
            duplicate_count_source=len(dup_source),
            duplicate_count_target=len(dup_target),
            mismatch_count=len(mismatches),
            quality_issue_count=len(quality_issues),
            relationship_issue_count=len(rel_issues),
            passed=passed,
        )

        return ValidationResult(
            run_id=run_id,
            config_name=cfg.name,
            summary=summary,
            field_mismatches=mismatches,
            missing_records=rec_result.missing.drop("__key__").to_dicts(),
            extra_records=rec_result.extra.drop("__key__").to_dicts(),
            duplicate_keys_source=dup_source.drop("__key__").to_dicts()
            if len(dup_source) > 0
            else [],
            duplicate_keys_target=dup_target.drop("__key__").to_dicts()
            if len(dup_target) > 0
            else [],
            quality_issues=quality_issue_dicts,
            relationship_issues=rel_issues,
            engine_version=_ENGINE_VERSION,
            started_at=started_at,
            completed_at=datetime.now(UTC),
        )

    def _load(
        self,
        connector_type: Any,
        path: str | None,
        options: dict[str, Any],
    ) -> Any:
        """Instantiate the correct connector and read data."""

        kwargs: dict[str, Any] = {}
        if path:
            kwargs["path"] = path
        kwargs.update(options)

        type_str = str(connector_type).lower()
        try:
            connector = ConnectorFactory.create(type_str, **kwargs)
        except ValueError as err:
            raise ValueError(f"Unsupported connector type: '{type_str}'") from err

        return connector.read()  # type: ignore[return-value]

    @staticmethod
    def _trim_all_strings(df: Any) -> Any:
        """Strip leading/trailing whitespace from all string columns."""
        import polars as pl

        str_cols = [c for c in df.columns if df[c].dtype == pl.Utf8]
        if not str_cols:
            return df
        return df.with_columns(
            [pl.col(c).str.strip_chars() for c in str_cols]
        )
