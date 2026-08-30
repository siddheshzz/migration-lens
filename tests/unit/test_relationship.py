"""
Unit tests for Phase 6 — RelationshipValidator and orchestrator integration.
"""
from __future__ import annotations

from pathlib import Path

import polars as pl
import pytest
import yaml

from migration_lens.engine.relationship import RelationshipIssue, RelationshipValidator


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def _contacts() -> pl.DataFrame:
    return pl.DataFrame({
        "Id": ["C001", "C002", "C003", "C004"],
        "Name": ["Alice", "Bob", "Carol", "Dave"],
        "AccountId": ["A001", "A002", "A999", None],  # A999 is orphan, None is null
    })


def _accounts() -> pl.DataFrame:
    return pl.DataFrame({
        "Id": ["A001", "A002", "A003"],
        "Name": ["Acme", "Globex", "Initech"],
    })


def _rule(
    name: str = "Contact → Account",
    foreign_key: str = "AccountId",
    reference_column: str = "Id",
    severity: str = "error",
) -> dict:
    return {
        "name": name,
        "foreign_key": foreign_key,
        "reference_column": reference_column,
        "severity": severity,
    }


# ---------------------------------------------------------------------------
# RelationshipValidator.validate()
# ---------------------------------------------------------------------------

class TestRelationshipValidatorValidate:
    def test_no_orphans_returns_none(self) -> None:
        contacts = pl.DataFrame({
            "AccountId": ["A001", "A002", "A001"],
        })
        accounts = _accounts()
        validator = RelationshipValidator([])
        result = validator.validate(contacts, accounts, _rule())
        assert result is None

    def test_orphan_detected(self) -> None:
        contacts = _contacts()
        accounts = _accounts()
        validator = RelationshipValidator([])
        result = validator.validate(contacts, accounts, _rule())
        assert isinstance(result, RelationshipIssue)
        assert result.orphan_count == 1
        assert "A999" in result.sample_values

    def test_null_fk_not_counted_as_orphan(self) -> None:
        """Null FK values are excluded before the anti-join."""
        contacts = _contacts()
        accounts = _accounts()
        validator = RelationshipValidator([])
        result = validator.validate(contacts, accounts, _rule())
        # Only A999 is orphan; the None FK is excluded
        assert result is not None
        assert result.orphan_count == 1

    def test_severity_preserved(self) -> None:
        contacts = _contacts()
        accounts = _accounts()
        validator = RelationshipValidator([])
        rule = _rule(severity="warning")
        result = validator.validate(contacts, accounts, rule)
        assert result is not None
        assert result.severity == "warning"

    def test_missing_fk_column_returns_none(self) -> None:
        contacts = pl.DataFrame({"Name": ["Alice"]})
        accounts = _accounts()
        validator = RelationshipValidator([])
        result = validator.validate(contacts, accounts, _rule(foreign_key="NonExistent"))
        assert result is None

    def test_missing_ref_column_returns_none(self) -> None:
        contacts = _contacts()
        accounts = pl.DataFrame({"Name": ["Acme"]})
        validator = RelationshipValidator([])
        result = validator.validate(contacts, accounts, _rule(reference_column="NonExistent"))
        assert result is None

    def test_sample_values_capped_at_5(self) -> None:
        contacts = pl.DataFrame({
            "AccountId": [f"MISSING_{i}" for i in range(20)],
        })
        accounts = _accounts()
        validator = RelationshipValidator([])
        result = validator.validate(contacts, accounts, _rule())
        assert result is not None
        assert len(result.sample_values) <= 5

    def test_rule_name_used_in_issue(self) -> None:
        contacts = _contacts()
        accounts = _accounts()
        validator = RelationshipValidator([])
        rule = _rule(name="My Custom Rule")
        result = validator.validate(contacts, accounts, rule)
        assert result is not None
        assert result.rule_name == "My Custom Rule"


# ---------------------------------------------------------------------------
# RelationshipValidator.run_all()
# ---------------------------------------------------------------------------

class TestRelationshipValidatorRunAll:
    def test_run_all_no_rules_returns_empty(self) -> None:
        validator = RelationshipValidator([])
        issues = validator.run_all(_contacts(), {})
        assert issues == []

    def test_run_all_missing_reference_dataset_skips_rule(self) -> None:
        rules = [{**_rule(), "reference_dataset": "account"}]
        validator = RelationshipValidator(rules)
        # Provide empty reference_datasets dict
        issues = validator.run_all(_contacts(), {})
        assert issues == []

    def test_run_all_finds_orphans(self) -> None:
        rules = [{**_rule(), "reference_dataset": "account"}]
        validator = RelationshipValidator(rules)
        issues = validator.run_all(_contacts(), {"account": _accounts()})
        assert len(issues) == 1
        assert issues[0].orphan_count == 1

    def test_run_all_multiple_rules(self) -> None:
        """Two rules — one with orphans, one clean."""
        contacts = pl.DataFrame({
            "AccountId": ["A001", "ORPHAN"],
            "OwnerId": ["U001", "U001"],
        })
        accounts = pl.DataFrame({"Id": ["A001", "A002"]})
        users = pl.DataFrame({"Id": ["U001", "U002"]})

        rules = [
            {"name": "Contact → Account", "foreign_key": "AccountId",
             "reference_dataset": "account", "reference_column": "Id", "severity": "error"},
            {"name": "Contact → Owner", "foreign_key": "OwnerId",
             "reference_dataset": "user", "reference_column": "Id", "severity": "warning"},
        ]
        validator = RelationshipValidator(rules)
        issues = validator.run_all(contacts, {"account": accounts, "user": users})
        assert len(issues) == 1
        assert issues[0].rule_name == "Contact → Account"

    def test_run_all_all_clean_returns_empty(self) -> None:
        contacts = pl.DataFrame({"AccountId": ["A001", "A002"]})
        accounts = pl.DataFrame({"Id": ["A001", "A002", "A003"]})
        rules = [{**_rule(), "reference_dataset": "account"}]
        validator = RelationshipValidator(rules)
        issues = validator.run_all(contacts, {"account": accounts})
        assert issues == []


# ---------------------------------------------------------------------------
# Orchestrator integration — relationship validation wired end-to-end
# ---------------------------------------------------------------------------

class TestOrchestratorRelationshipIntegration:
    def _write_csv(self, path: Path, df: pl.DataFrame) -> None:
        df.write_csv(str(path))

    def test_no_relationships_config_no_issues(self, tmp_path: Path) -> None:
        from migration_lens.engine.orchestrator import ValidationOrchestrator, load_config

        src = tmp_path / "source.csv"
        tgt = tmp_path / "target.csv"
        data = pl.DataFrame({
            "FirstName": ["Alice"], "LastName": ["Smith"],
            "DateOfBirth": ["1990-01-01"], "Phone": ["555-0001"],
        })
        self._write_csv(src, data)
        self._write_csv(tgt, data)

        cfg_yaml = f"""
name: Rel Test
source:
  type: csv
  path: {src}
target:
  type: csv
  path: {tgt}
key:
  source_fields: [FirstName, LastName, DateOfBirth, Phone]
"""
        cfg_file = tmp_path / "cfg.yaml"
        cfg_file.write_text(cfg_yaml)
        cfg = load_config(cfg_file)
        result = ValidationOrchestrator(cfg).run()
        assert result.relationship_issues == []
        assert result.summary.relationship_issue_count == 0

    def test_relationship_orphans_detected(self, tmp_path: Path) -> None:
        from migration_lens.engine.orchestrator import ValidationOrchestrator, load_config

        src = tmp_path / "source.csv"
        tgt = tmp_path / "target.csv"
        accounts = tmp_path / "accounts.csv"

        self._write_csv(src, pl.DataFrame({
            "FirstName": ["Alice"], "LastName": ["Smith"],
            "DateOfBirth": ["1990-01-01"], "Phone": ["555-0001"],
        }))
        target_data = pl.DataFrame({
            "FirstName": ["Alice"], "LastName": ["Smith"],
            "DateOfBirth": ["1990-01-01"], "Phone": ["555-0001"],
            "AccountId": ["MISSING_ACCOUNT"],  # orphan FK
        })
        self._write_csv(tgt, target_data)
        self._write_csv(accounts, pl.DataFrame({"Id": ["A001", "A002"]}))

        cfg_yaml = f"""
name: Rel Test
source:
  type: csv
  path: {src}
target:
  type: csv
  path: {tgt}
key:
  source_fields: [FirstName, LastName, DateOfBirth, Phone]
"""
        cfg_file = tmp_path / "cfg.yaml"
        cfg_file.write_text(cfg_yaml)
        cfg = load_config(cfg_file)

        # Load reference dataset and inject
        ref_df = pl.read_csv(str(accounts))

        from migration_lens.engine.orchestrator import ValidationOrchestrator
        from migration_lens.models.config import RelationshipConfig

        cfg.relationships = [
            RelationshipConfig(
                name="Contact → Account",
                foreign_key="AccountId",
                reference_dataset="account",
                reference_column="Id",
            )
        ]
        result = ValidationOrchestrator(cfg, reference_datasets={"account": ref_df}).run()
        assert result.summary.relationship_issue_count == 1
        assert result.relationship_issues[0]["orphan_count"] == 1
        assert result.summary.passed is False

    def test_relationship_config_parsed_from_yaml(self, tmp_path: Path) -> None:
        """RelationshipConfig is parsed correctly from YAML relationships list."""
        from migration_lens.engine.orchestrator import load_config

        src = tmp_path / "source.csv"
        tgt = tmp_path / "target.csv"
        pl.DataFrame({"Id": ["1"], "Name": ["x"]}).write_csv(str(src))
        pl.DataFrame({"Id": ["1"], "Name": ["x"]}).write_csv(str(tgt))

        cfg_yaml = f"""
name: Rel Config Test
source:
  type: csv
  path: {src}
target:
  type: csv
  path: {tgt}
key:
  source_fields: [Id]
relationships:
  - name: "Contact to Account"
    foreign_key: AccountId
    references:
      dataset: account
      column: Id
    on_missing: error
"""
        cfg_file = tmp_path / "cfg.yaml"
        cfg_file.write_text(cfg_yaml)
        cfg = load_config(cfg_file)
        assert len(cfg.relationships) == 1
        assert cfg.relationships[0].foreign_key == "AccountId"
        assert cfg.relationships[0].reference_dataset == "account"
        assert cfg.relationships[0].reference_column == "Id"
