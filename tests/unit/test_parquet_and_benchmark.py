"""
Unit tests for Phase 4 — ParquetConnector and BenchmarkRunner.
"""
from __future__ import annotations

from pathlib import Path

import polars as pl
import pytest

from migration_lens.connectors.base import ConnectorFactory
from migration_lens.connectors.parquet import ParquetConnector


# ---------------------------------------------------------------------------
# ParquetConnector
# ---------------------------------------------------------------------------

def _write_parquet(path: Path, n: int = 5) -> pl.DataFrame:
    """Write a small test Parquet file and return the DataFrame."""
    df = pl.DataFrame({
        "FirstName": ["Alice", "Bob", "Carol", "David", "Eve"][:n],
        "LastName": ["Smith", "Jones", "Williams", "Brown", "Taylor"][:n],
        "Email": [f"user{i}@test.com" for i in range(n)],
        "Status": ["Active", "Inactive", "Active", "Pending", "Active"][:n],
    })
    df.write_parquet(str(path))
    return df


class TestParquetConnector:
    def test_read_returns_dataframe(self, tmp_path: Path) -> None:
        p = tmp_path / "data.parquet"
        expected = _write_parquet(p)
        result = ParquetConnector(str(p)).read()
        assert isinstance(result, pl.DataFrame)
        assert result.shape == expected.shape

    def test_read_preserves_columns(self, tmp_path: Path) -> None:
        p = tmp_path / "data.parquet"
        expected = _write_parquet(p)
        result = ParquetConnector(str(p)).read()
        assert result.columns == expected.columns

    def test_read_preserves_values(self, tmp_path: Path) -> None:
        p = tmp_path / "data.parquet"
        expected = _write_parquet(p)
        result = ParquetConnector(str(p)).read()
        assert result["FirstName"].to_list() == expected["FirstName"].to_list()

    def test_schema_returns_dict(self, tmp_path: Path) -> None:
        p = tmp_path / "data.parquet"
        _write_parquet(p)
        schema = ParquetConnector(str(p)).schema()
        assert isinstance(schema, dict)
        assert "FirstName" in schema

    def test_registered_in_factory(self) -> None:
        """ParquetConnector must be auto-registered when module is imported."""
        # Already imported at top of this file — registration happens on import
        assert "parquet" in ConnectorFactory._registry

    def test_factory_creates_parquet_connector(self, tmp_path: Path) -> None:
        p = tmp_path / "data.parquet"
        _write_parquet(p)
        connector = ConnectorFactory.create("parquet", path=str(p))
        assert isinstance(connector, ParquetConnector)
        df = connector.read()
        assert len(df) == 5


# ---------------------------------------------------------------------------
# BenchmarkRunner
# ---------------------------------------------------------------------------

class TestBenchmarkRunner:
    def _make_config(self, tmp_path: Path) -> object:
        """Create a minimal MigrationConfig pointing at small CSV fixtures."""
        import yaml
        from migration_lens.engine.orchestrator import load_config

        src = tmp_path / "source.csv"
        tgt = tmp_path / "target.csv"
        # Write minimal CSV fixtures
        pl.DataFrame({
            "FirstName": ["Alice", "Bob"],
            "LastName": ["Smith", "Jones"],
            "DateOfBirth": ["1990-01-01", "1985-05-15"],
            "Phone": ["555-0001", "555-0002"],
            "Email": ["alice@test.com", "bob@test.com"],
            "Status": ["Active", "Inactive"],
        }).write_csv(str(src))
        pl.DataFrame({
            "FirstName": ["Alice", "Bob"],
            "LastName": ["Smith", "Jones"],
            "DateOfBirth": ["1990-01-01", "1985-05-15"],
            "Phone": ["555-0001", "555-0002"],
            "Email": ["alice@test.com", "bob@test.com"],
            "Status": ["Active", "Inactive"],
        }).write_csv(str(tgt))

        config_data = {
            "name": "Benchmark Test",
            "source": {"type": "csv", "path": str(src)},
            "target": {"type": "csv", "path": str(tgt)},
            "key": {"source_fields": ["FirstName", "LastName", "DateOfBirth", "Phone"]},
            "field_mappings": [
                {"source": "Email", "target": "Email"},
                {"source": "Status", "target": "Status"},
            ],
        }
        cfg_path = tmp_path / "bench.yaml"
        cfg_path.write_text(yaml.dump(config_data), encoding="utf-8")
        return load_config(cfg_path)

    def test_run_returns_benchmark_result(self, tmp_path: Path) -> None:
        from migration_lens.engine.benchmark import BenchmarkResult, BenchmarkRunner

        cfg = self._make_config(tmp_path)
        result = BenchmarkRunner(cfg, dataset_size="test").run()
        assert isinstance(result, BenchmarkResult)

    def test_run_has_stages(self, tmp_path: Path) -> None:
        from migration_lens.engine.benchmark import BenchmarkRunner

        cfg = self._make_config(tmp_path)
        result = BenchmarkRunner(cfg, dataset_size="test").run()
        stage_names = [s.name for s in result.stages]
        assert "load_source" in stage_names
        assert "load_target" in stage_names
        assert "reconcile" in stage_names
        assert "compare" in stage_names
        assert "quality" in stage_names

    def test_run_total_elapsed_positive(self, tmp_path: Path) -> None:
        from migration_lens.engine.benchmark import BenchmarkRunner

        cfg = self._make_config(tmp_path)
        result = BenchmarkRunner(cfg, dataset_size="test").run()
        assert result.total_elapsed_ms > 0

    def test_run_has_run_id(self, tmp_path: Path) -> None:
        from migration_lens.engine.benchmark import BenchmarkRunner

        cfg = self._make_config(tmp_path)
        result = BenchmarkRunner(cfg, dataset_size="test").run()
        assert result.run_id != ""
        assert len(result.run_id) == 36  # UUID4 length

    def test_as_markdown_row(self, tmp_path: Path) -> None:
        from migration_lens.engine.benchmark import BenchmarkRunner

        cfg = self._make_config(tmp_path)
        result = BenchmarkRunner(cfg, dataset_size="10k").run()
        row = result.as_markdown_row()
        assert "10k" in row
        assert "|" in row

    def test_dataset_size_label_preserved(self, tmp_path: Path) -> None:
        from migration_lens.engine.benchmark import BenchmarkRunner

        cfg = self._make_config(tmp_path)
        result = BenchmarkRunner(cfg, dataset_size="custom-label").run()
        assert result.dataset_size == "custom-label"


# ---------------------------------------------------------------------------
# generate_fixtures script
# ---------------------------------------------------------------------------

class TestGenerateFixtures:
    def test_generates_source_and_target(self, tmp_path: Path) -> None:
        from scripts.generate_fixtures import generate  # type: ignore[import]

        generate(100, tmp_path, seed=42)
        assert (tmp_path / "source.csv").exists()
        assert (tmp_path / "target.csv").exists()
        assert (tmp_path / "source.parquet").exists()
        assert (tmp_path / "target.parquet").exists()

    def test_source_has_correct_row_count(self, tmp_path: Path) -> None:
        from scripts.generate_fixtures import generate  # type: ignore[import]

        generate(200, tmp_path, seed=42)
        df = pl.read_csv(str(tmp_path / "source.csv"))
        assert df.shape[0] == 200

    def test_target_has_missing_records(self, tmp_path: Path) -> None:
        from scripts.generate_fixtures import generate  # type: ignore[import]

        generate(200, tmp_path, seed=42)
        src = pl.read_csv(str(tmp_path / "source.csv"))
        tgt = pl.read_csv(str(tmp_path / "target.csv"))
        # Target must have fewer records than source (~0.5% removed)
        assert len(tgt) < len(src)

    def test_parse_size_k(self) -> None:
        from scripts.generate_fixtures import _parse_size  # type: ignore[import]

        assert _parse_size("10k") == 10_000
        assert _parse_size("100k") == 100_000

    def test_parse_size_m(self) -> None:
        from scripts.generate_fixtures import _parse_size  # type: ignore[import]

        assert _parse_size("1m") == 1_000_000

    def test_parquet_readable_by_connector(self, tmp_path: Path) -> None:
        from scripts.generate_fixtures import generate  # type: ignore[import]

        generate(50, tmp_path, seed=1)
        df = ParquetConnector(str(tmp_path / "target.parquet")).read()
        assert len(df) > 0
        assert "FirstName" in df.columns
