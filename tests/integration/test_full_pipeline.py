"""Integration tests — full pipeline end-to-end."""
from __future__ import annotations

from pathlib import Path

import pytest

from migration_lens.engine.orchestrator import ValidationOrchestrator, load_config

# Resolve fixture paths relative to this file so tests work from any cwd
_FIXTURES = Path(__file__).parent.parent / "fixtures"


@pytest.mark.integration
def test_full_pipeline_source_vs_target_with_transformation(tmp_path: Path) -> None:
    """End-to-end: source.csv → target.csv with Status value_map.

    source.csv has 10 rows with Status in {A, I, P}.
    target.csv has 10 rows (shuffled) with Status in {Active, Inactive, Pending}.
    After applying the value_map transformation, all 10 records should match cleanly.
    """
    src = _FIXTURES / "source.csv"
    tgt = _FIXTURES / "target.csv"
    config_yaml = f"""
name: Contact Integration Test
source:
  type: csv
  path: {src}
target:
  type: csv
  path: {tgt}
key:
  source_fields:
    - FirstName
    - LastName
    - DateOfBirth
    - Phone
field_mappings:
  - source: FirstName
    target: FirstName
  - source: LastName
    target: LastName
  - source: DateOfBirth
    target: DateOfBirth
  - source: Phone
    target: Phone
  - source: Email
    target: Email
  - source: Status
    target: Status
    transformations:
      - type: value_map
        params:
          A: Active
          I: Inactive
          P: Pending
"""
    config_file = tmp_path / "contact_test.yaml"
    config_file.write_text(config_yaml, encoding="utf-8")

    config = load_config(config_file)
    result = ValidationOrchestrator(config).run()

    assert result.summary.source_count == 10
    assert result.summary.target_count == 10
    assert result.summary.matched_count == 10
    assert result.summary.missing_count == 0
    assert result.summary.extra_count == 0
    assert result.summary.mismatch_count == 0
    assert result.summary.passed is True
    assert result.config_name == "Contact Integration Test"
    assert result.run_id != ""


@pytest.mark.integration
def test_full_pipeline_detects_missing_records(tmp_path: Path) -> None:
    """source.csv has 10 rows, missing.csv has 8 — 2 should be missing."""
    config_yaml = f"""
name: Missing Test
source:
  type: csv
  path: {_FIXTURES / "source.csv"}
target:
  type: csv
  path: {_FIXTURES / "missing.csv"}
key:
  source_fields:
    - FirstName
    - LastName
    - DateOfBirth
    - Phone
field_mappings:
  - source: FirstName
    target: FirstName
  - source: LastName
    target: LastName
  - source: DateOfBirth
    target: DateOfBirth
  - source: Phone
    target: Phone
  - source: Email
    target: Email
  - source: Status
    target: Status
    transformations:
      - type: value_map
        params:
          A: Active
          I: Inactive
          P: Pending
"""
    config_file = tmp_path / "missing_test.yaml"
    config_file.write_text(config_yaml, encoding="utf-8")

    config = load_config(config_file)
    result = ValidationOrchestrator(config).run()

    assert result.summary.source_count == 10
    assert result.summary.target_count == 8
    assert result.summary.missing_count == 2
    assert result.summary.extra_count == 0
    assert result.summary.passed is False


@pytest.mark.integration
def test_full_pipeline_detects_duplicates(tmp_path: Path) -> None:
    """duplicate.csv has duplicate composite keys — detected before matching."""
    config_yaml = f"""
name: Duplicate Test
source:
  type: csv
  path: {_FIXTURES / "duplicate.csv"}
target:
  type: csv
  path: {_FIXTURES / "target.csv"}
key:
  source_fields:
    - FirstName
    - LastName
    - DateOfBirth
    - Phone
field_mappings:
  - source: FirstName
    target: FirstName
"""
    config_file = tmp_path / "dup_test.yaml"
    config_file.write_text(config_yaml, encoding="utf-8")

    config = load_config(config_file)
    result = ValidationOrchestrator(config).run()

    # John Smith and Alice Johnson each appear twice in duplicate.csv
    assert result.summary.duplicate_count_source > 0


@pytest.mark.integration
def test_load_config_from_fixture_yaml() -> None:
    """load_config() must parse tests/fixtures/contact_test.yaml correctly."""
    config = load_config("tests/fixtures/contact_test.yaml")
    assert config.name == "Contact Test"
    assert config.key.source_fields == ["FirstName", "LastName", "DateOfBirth", "Phone"]
    assert len(config.field_mappings) == 6
    # Status field should have a value_map transformation
    status_mapping = next(fm for fm in config.field_mappings if fm.source == "Status")
    assert len(status_mapping.transformations) == 1
    assert status_mapping.transformations[0].type == "value_map"


@pytest.mark.integration
def test_full_pipeline_quality_issues_wired(tmp_path: Path) -> None:
    """Quality rules in config are executed and issues appear in result."""
    src = _FIXTURES / "source.csv"
    tgt = _FIXTURES / "target.csv"
    config_yaml = f"""
name: Quality Integration Test
source:
  type: csv
  path: {src}
target:
  type: csv
  path: {tgt}
key:
  source_fields:
    - FirstName
    - LastName
    - DateOfBirth
    - Phone
quality:
  required_fields:
    - FirstName
    - LastName
  unique_fields:
    - Email
"""
    config_file = tmp_path / "quality_test.yaml"
    config_file.write_text(config_yaml, encoding="utf-8")

    config = load_config(config_file)
    # Verify config parsed correctly
    assert config.quality.required_fields == ["FirstName", "LastName"]
    assert config.quality.unique_fields == ["Email"]

    result = ValidationOrchestrator(config).run()

    # quality_issues is a list of dicts
    assert isinstance(result.quality_issues, list)
    # summary quality_issue_count must match
    assert result.summary.quality_issue_count == len(result.quality_issues)
    # Each issue must have the expected keys
    for issue in result.quality_issues:
        assert "rule_type" in issue
        assert "column" in issue
        assert "affected_count" in issue
        assert "severity" in issue


@pytest.mark.integration
def test_full_pipeline_quality_no_config_no_issues(tmp_path: Path) -> None:
    """Without quality config, quality_issue_count == 0 and quality_issues is empty."""
    src = _FIXTURES / "source.csv"
    tgt = _FIXTURES / "target.csv"
    config_yaml = f"""
name: No Quality Test
source:
  type: csv
  path: {src}
target:
  type: csv
  path: {tgt}
key:
  source_fields:
    - FirstName
    - LastName
    - DateOfBirth
    - Phone
"""
    config_file = tmp_path / "no_quality_test.yaml"
    config_file.write_text(config_yaml, encoding="utf-8")

    config = load_config(config_file)
    result = ValidationOrchestrator(config).run()

    assert result.quality_issues == []
    assert result.summary.quality_issue_count == 0
