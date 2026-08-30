"""
BenchmarkRunner — measures per-stage timing and peak memory for a validation run.

Uses ``time.perf_counter`` for wall-clock timing and ``tracemalloc`` for peak
resident memory. All measurements are deterministic across runs on the same
input data.
"""

from __future__ import annotations

import time
import tracemalloc
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import polars as pl

from migration_lens.connectors.base import ConnectorFactory
from migration_lens.engine.comparator import Comparator
from migration_lens.engine.matcher import DuplicateDetector, KeyEngine
from migration_lens.engine.orchestrator import ValidationOrchestrator, _ENGINE_VERSION
from migration_lens.engine.reconciler import Reconciler
from migration_lens.models.config import MigrationConfig
from migration_lens.quality.rules import QualityEngine


@dataclass
class StageResult:
    """Timing and memory for a single pipeline stage.

    Attributes
    ----------
    name:
        Stage label (e.g. ``"load_source"``).
    elapsed_ms:
        Wall-clock time in milliseconds.
    peak_memory_kb:
        Peak resident memory allocated during this stage in kilobytes.
    rows:
        Number of rows processed (if applicable).
    """

    name: str
    elapsed_ms: float
    peak_memory_kb: float
    rows: int = 0


@dataclass
class BenchmarkResult:
    """Full benchmark result for one run.

    Attributes
    ----------
    run_id:
        Unique identifier for this benchmark run.
    dataset_size:
        Label describing the dataset (e.g. ``"10k"``).
    engine_version:
        Migration Lens version string.
    recorded_at:
        UTC timestamp when the benchmark was recorded.
    stages:
        Per-stage timing and memory results.
    total_elapsed_ms:
        Total wall-clock time in milliseconds.
    peak_memory_kb:
        Peak memory across all stages in kilobytes.
    """

    run_id: str
    dataset_size: str
    engine_version: str
    recorded_at: str
    stages: list[StageResult] = field(default_factory=list)
    total_elapsed_ms: float = 0.0
    peak_memory_kb: float = 0.0

    def as_markdown_row(self) -> str:
        """Return a Markdown table row for ``docs/performance.md``."""
        stage_summary = " | ".join(
            f"{s.name}: {s.elapsed_ms:.1f}ms" for s in self.stages
        )
        return (
            f"| {self.recorded_at} | {self.dataset_size} | "
            f"{self.total_elapsed_ms:.1f} | {self.peak_memory_kb:.0f} | "
            f"{stage_summary} |"
        )


def _timed(label: str, fn: Any, *args: Any, **kwargs: Any) -> tuple[Any, StageResult]:
    """Run *fn* with timing and tracemalloc peak measurement.

    Returns
    -------
    tuple
        ``(result, StageResult)``
    """
    tracemalloc.start()
    t0 = time.perf_counter()
    result = fn(*args, **kwargs)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return result, StageResult(
        name=label,
        elapsed_ms=round(elapsed_ms, 3),
        peak_memory_kb=round(peak / 1024, 1),
    )


class BenchmarkRunner:
    """Run the full validation pipeline with per-stage timing and memory tracking.

    Parameters
    ----------
    config:
        Validated :class:`~migration_lens.models.config.MigrationConfig`.
    dataset_size:
        Human-readable label for the dataset size (e.g. ``"10k"``).
    """

    def __init__(self, config: MigrationConfig, dataset_size: str = "unknown") -> None:
        self.config = config
        self.dataset_size = dataset_size

    def run(self) -> BenchmarkResult:
        """Execute the full pipeline with per-stage instrumentation.

        Returns
        -------
        BenchmarkResult
            All per-stage timings and peak memory.
        """
        import uuid

        cfg = self.config
        stages: list[StageResult] = []

        total_t0 = time.perf_counter()

        # --- Stage: load source ---
        source_df, s = _timed(
            "load_source",
            self._load,
            cfg.source.type,
            cfg.source.path,
            cfg.source.options,
        )
        s.rows = len(source_df)
        stages.append(s)

        # --- Stage: load target ---
        target_df, s = _timed(
            "load_target",
            self._load,
            cfg.target.type,
            cfg.target.path,
            cfg.target.options,
        )
        s.rows = len(target_df)
        stages.append(s)

        # --- Stage: normalize (trim whitespace) ---
        if cfg.trim_whitespace:
            source_df, s = _timed("normalize", ValidationOrchestrator._trim_all_strings, source_df)
            stages.append(s)
            target_df, _ = _timed("normalize_target", ValidationOrchestrator._trim_all_strings, target_df)

        # --- Stage: key generation ---
        source_fields = cfg.key.source_fields
        target_fields = cfg.key.target_fields or source_fields
        sep = cfg.key.separator

        (source_df, target_df), s = _timed(
            "key_gen",
            self._key_gen,
            source_df, target_df, source_fields, target_fields, sep,
        )
        s.rows = len(source_df)
        stages.append(s)

        # --- Stage: duplicate detection ---
        detector = DuplicateDetector()
        dup_source, s = _timed("dup_detect", detector.find_duplicates, source_df)
        stages.append(s)

        # --- Stage: reconcile ---
        reconciler = Reconciler()
        rec_result, s = _timed("reconcile", reconciler.reconcile, source_df, target_df)
        s.rows = rec_result.matched_count
        stages.append(s)

        # --- Stage: compare ---
        field_mappings = [fm.model_dump() for fm in cfg.field_mappings]
        comparator = Comparator(
            field_mappings=field_mappings,
            case_sensitive=True,
            ignore_whitespace=cfg.trim_whitespace,
        )
        mismatches, s = _timed("compare", comparator.compare, rec_result.matched)
        s.rows = len(mismatches)
        stages.append(s)

        # --- Stage: quality ---
        qcfg = cfg.quality
        qe = QualityEngine(
            required_fields=qcfg.required_fields,
            unique_fields=qcfg.unique_fields,
            detect_encoding_anomalies=qcfg.detect_encoding_anomalies,
            format_rules=qcfg.format_rules,
        )
        quality_issues, s = _timed("quality", qe.run, target_df)
        s.rows = len(quality_issues)
        stages.append(s)

        total_elapsed_ms = (time.perf_counter() - total_t0) * 1000
        peak_memory_kb = max((s.peak_memory_kb for s in stages), default=0.0)

        return BenchmarkResult(
            run_id=str(uuid.uuid4()),
            dataset_size=self.dataset_size,
            engine_version=_ENGINE_VERSION,
            recorded_at=datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC"),
            stages=stages,
            total_elapsed_ms=round(total_elapsed_ms, 3),
            peak_memory_kb=peak_memory_kb,
        )

    @staticmethod
    def _load(connector_type: Any, path: str | None, options: dict[str, Any]) -> pl.DataFrame:
        kwargs: dict[str, Any] = {}
        if path:
            kwargs["path"] = path
        kwargs.update(options)
        type_str = str(connector_type).lower()
        connector = ConnectorFactory.create(type_str, **kwargs)
        return connector.read()  # type: ignore[return-value]

    @staticmethod
    def _key_gen(
        source_df: pl.DataFrame,
        target_df: pl.DataFrame,
        source_fields: list[str],
        target_fields: list[str],
        sep: str,
    ) -> tuple[pl.DataFrame, pl.DataFrame]:
        src_engine = KeyEngine(source_fields, sep)
        tgt_engine = KeyEngine(target_fields, sep)
        return src_engine.add_key_column(source_df), tgt_engine.add_key_column(target_df)
