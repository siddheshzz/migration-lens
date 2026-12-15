"""
Unit tests for Phase 5 connectors — SqlConnector, RestApiConnector, SalesforceConnector.

SqlConnector tests use SQLite (no Docker required).
RestApiConnector tests use httpx MockTransport (no network required).
SalesforceConnector tests verify ImportError guard and record cleaning logic.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import polars as pl
import pytest

from migration_lens.connectors.base import ConnectorFactory


# ---------------------------------------------------------------------------
# SqlConnector — SQLite-backed unit tests (no external DB needed)
# ---------------------------------------------------------------------------

class TestSqlConnector:
    def _sqlite_url(self, db_path: Path) -> str:
        return f"sqlite:///{db_path}"

    def _create_db(self, db_path: Path) -> None:
        conn = sqlite3.connect(str(db_path))
        conn.execute(
            "CREATE TABLE contacts "
            "(id INTEGER PRIMARY KEY, name TEXT, email TEXT, status TEXT)"
        )
        conn.executemany(
            "INSERT INTO contacts VALUES (?, ?, ?, ?)",
            [
                (1, "Alice Smith", "alice@test.com", "Active"),
                (2, "Bob Jones", "bob@test.com", "Inactive"),
                (3, "Carol White", "carol@test.com", "Active"),
            ],
        )
        conn.commit()
        conn.close()

    def test_read_with_query(self, tmp_path: Path) -> None:
        db = tmp_path / "test.db"
        self._create_db(db)
        from migration_lens.connectors.sql import SqlConnector

        df = SqlConnector(
            connection_string=self._sqlite_url(db),
            query="SELECT * FROM contacts",
        ).read()
        assert isinstance(df, pl.DataFrame)
        assert df.shape[0] == 3
        assert "name" in df.columns

    def test_read_with_table(self, tmp_path: Path) -> None:
        db = tmp_path / "test.db"
        self._create_db(db)
        from migration_lens.connectors.sql import SqlConnector

        df = SqlConnector(
            connection_string=self._sqlite_url(db),
            table="contacts",
        ).read()
        assert df.shape[0] == 3

    def test_read_filtered_query(self, tmp_path: Path) -> None:
        db = tmp_path / "test.db"
        self._create_db(db)
        from migration_lens.connectors.sql import SqlConnector

        df = SqlConnector(
            connection_string=self._sqlite_url(db),
            query="SELECT * FROM contacts WHERE status = 'Active'",
        ).read()
        assert df.shape[0] == 2

    def test_raises_without_query_or_table(self) -> None:
        from migration_lens.connectors.sql import SqlConnector

        with pytest.raises(ValueError, match="Either 'query' or 'table'"):
            SqlConnector(connection_string="sqlite:///:memory:")

    def test_registered_in_factory(self) -> None:
        from migration_lens.connectors.sql import SqlConnector  # noqa: F401 — triggers registration

        assert "sql" in ConnectorFactory._registry
        assert "sqlite" in ConnectorFactory._registry
        assert "postgresql" in ConnectorFactory._registry
        assert "mysql" in ConnectorFactory._registry

    def test_factory_creates_sql_connector(self, tmp_path: Path) -> None:
        db = tmp_path / "test.db"
        self._create_db(db)
        from migration_lens.connectors.sql import SqlConnector

        connector = ConnectorFactory.create(
            "sqlite",
            connection_string=self._sqlite_url(db),
            query="SELECT * FROM contacts",
        )
        assert isinstance(connector, SqlConnector)
        df = connector.read()
        assert len(df) == 3

    def test_missing_sqlalchemy_raises_import_error(self, tmp_path: Path) -> None:
        from migration_lens.connectors.sql import SqlConnector

        connector = SqlConnector(
            connection_string="sqlite:///:memory:",
            query="SELECT 1",
        )
        # Patch sqlalchemy away to simulate it not being installed
        import builtins
        real_import = builtins.__import__

        def mock_import(name: str, *args: Any, **kwargs: Any) -> Any:
            if name == "sqlalchemy":
                raise ImportError("No module named 'sqlalchemy'")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=mock_import):
            with pytest.raises(ImportError, match="sqlalchemy"):
                connector.read()


# ---------------------------------------------------------------------------
# RestApiConnector — httpx MockTransport (no network)
# ---------------------------------------------------------------------------

class TestRestApiConnector:
    def _make_client_patch(self, responses: list[dict]) -> Any:
        """Return a context manager mock that yields a client returning responses in order."""
        import httpx

        call_count = 0

        class MockResponse:
            def __init__(self, data: dict) -> None:
                self._data = data
                self.status_code = 200
                self.text = ""

            def json(self) -> dict:
                return self._data

        class MockClient:
            def __init__(self, *a: Any, **kw: Any) -> None:
                pass

            def __enter__(self) -> "MockClient":
                return self

            def __exit__(self, *a: Any) -> None:
                pass

            def get(self, url: str, **kwargs: Any) -> MockResponse:
                nonlocal call_count
                r = MockResponse(responses[min(call_count, len(responses) - 1)])
                call_count += 1
                return r

        return MockClient

    def _mock_httpx(self, response_data: Any) -> Any:
        """Return a context-manager mock for httpx.Client."""
        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = response_data
        mock_resp.text = ""
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.return_value = mock_resp

        mock_httpx = MagicMock()
        mock_httpx.Client.return_value = mock_client
        return mock_httpx

    def test_read_no_pagination(self) -> None:
        from migration_lens.connectors.api import RestApiConnector

        records = [{"id": 1, "name": "Alice"}, {"id": 2, "name": "Bob"}]
        mock_httpx = self._mock_httpx(records)

        with patch("migration_lens.connectors.api._httpx_module", mock_httpx):
            df = RestApiConnector(url="https://api.test/items").read()
            assert isinstance(df, pl.DataFrame)
            assert len(df) == 2
            assert "id" in df.columns

    def test_read_with_response_path(self) -> None:
        from migration_lens.connectors.api import RestApiConnector

        body = {"data": {"records": [{"id": 1}, {"id": 2}]}}
        mock_httpx = self._mock_httpx(body)

        with patch("migration_lens.connectors.api._httpx_module", mock_httpx):
            df = RestApiConnector(
                url="https://api.test/items",
                response_path="data.records",
            ).read()
            assert len(df) == 2

    def test_raises_on_http_error(self) -> None:
        from migration_lens.connectors.api import RestApiConnector

        mock_client = MagicMock()
        mock_resp = MagicMock()
        mock_resp.status_code = 401
        mock_resp.text = "Unauthorized"
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.get.return_value = mock_resp
        mock_httpx = MagicMock()
        mock_httpx.Client.return_value = mock_client

        with patch("migration_lens.connectors.api._httpx_module", mock_httpx):
            with pytest.raises(RuntimeError, match="HTTP 401"):
                RestApiConnector(url="https://api.test/items").read()

    def test_registered_in_factory(self) -> None:
        from migration_lens.connectors.api import RestApiConnector  # noqa: F401

        assert "api" in ConnectorFactory._registry
        assert "rest" in ConnectorFactory._registry

    def test_missing_httpx_raises_import_error(self) -> None:
        from migration_lens.connectors.api import RestApiConnector

        connector = RestApiConnector(url="https://api.test/items")
        with patch("migration_lens.connectors.api._httpx_module", None):
            with pytest.raises(ImportError, match="httpx"):
                connector.read()

    def test_empty_response_returns_empty_dataframe(self) -> None:
        from migration_lens.connectors.api import RestApiConnector

        mock_httpx = self._mock_httpx([])

        with patch("migration_lens.connectors.api._httpx_module", mock_httpx):
            df = RestApiConnector(url="https://api.test/items").read()
            assert isinstance(df, pl.DataFrame)
            assert len(df) == 0

    def test_extract_records_with_valid_path(self) -> None:
        from migration_lens.connectors.api import RestApiConnector

        c = RestApiConnector(url="http://x", response_path="a.b")
        assert c._extract_records({"a": {"b": [{"x": 1}]}}) == [{"x": 1}]

    def test_extract_records_missing_path_returns_empty(self) -> None:
        from migration_lens.connectors.api import RestApiConnector

        c = RestApiConnector(url="http://x", response_path="missing.path")
        assert c._extract_records({"a": 1}) == []


# ---------------------------------------------------------------------------
# SalesforceConnector — unit tests (no Salesforce credentials needed)
# ---------------------------------------------------------------------------

class TestSalesforceConnector:
    def test_raises_import_error_when_simple_salesforce_missing(self) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector

        connector = SalesforceConnector(
            username="u", password="p", security_token="t",
            soql="SELECT Id FROM Contact",
        )
        import builtins
        real_import = builtins.__import__

        def mock_import(name: str, *args: Any, **kwargs: Any) -> Any:
            if name == "simple_salesforce":
                raise ImportError("No module named 'simple_salesforce'")
            return real_import(name, *args, **kwargs)

        with patch("builtins.__import__", side_effect=mock_import):
            with pytest.raises(ImportError, match="simple-salesforce"):
                connector.read()

    def test_clean_records_removes_attributes(self) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector

        records = [
            {"attributes": {"type": "Contact"}, "Id": "001", "Name": "Alice"},
            {"attributes": {"type": "Contact"}, "Id": "002", "Name": "Bob"},
        ]
        cleaned = SalesforceConnector._clean_records(records)
        assert "attributes" not in cleaned[0]
        assert cleaned[0] == {"Id": "001", "Name": "Alice"}

    def test_to_dataframe_empty_returns_empty(self) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector

        df = SalesforceConnector._to_dataframe([])
        assert isinstance(df, pl.DataFrame)
        assert len(df) == 0

    def test_to_dataframe_with_records(self) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector

        records = [{"Id": "001", "Name": "Alice"}, {"Id": "002", "Name": "Bob"}]
        df = SalesforceConnector._to_dataframe(records)
        assert len(df) == 2
        assert "Id" in df.columns

    def test_registered_in_factory(self) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector  # noqa: F401

        assert "salesforce" in ConnectorFactory._registry

    def test_read_with_mocked_sf(self) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector

        mock_sf = MagicMock()
        mock_sf.query_all.return_value = {
            "records": [
                {"attributes": {"type": "Contact"}, "Id": "001", "Name": "Alice"},
                {"attributes": {"type": "Contact"}, "Id": "002", "Name": "Bob"},
            ]
        }

        connector = SalesforceConnector(
            username="u", password="p", security_token="t",
            soql="SELECT Id, Name FROM Contact",
        )
        with patch.object(connector, "_connect", return_value=mock_sf):
            df = connector.read()

        assert len(df) == 2
        assert df["Name"].to_list() == ["Alice", "Bob"]


class TestSalesforceConnectorHardening:
    def test_flattens_relationship_fields(self) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector

        records = [
            {"attributes": {"type": "Contact"}, "Id": "003A", "Account": None},
            {
                "attributes": {"type": "Contact"},
                "Id": "003B",
                "Account": {"attributes": {"type": "Account"}, "Legacy_Id__c": "OLD-9"},
            },
        ]
        df = SalesforceConnector._to_dataframe(SalesforceConnector._clean_records(records))
        assert "Account.Legacy_Id__c" in df.columns
        assert df["Account.Legacy_Id__c"].to_list() == [None, "OLD-9"]

    def test_credentials_read_from_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector

        monkeypatch.setenv("SALESFORCE_ACCESS_TOKEN", "tok")
        monkeypatch.setenv("SALESFORCE_INSTANCE_URL", "https://x.my.salesforce.com")
        c = SalesforceConnector(soql="SELECT Id FROM Account")
        assert c.access_token == "tok"
        assert c.instance_url == "https://x.my.salesforce.com"

    def test_missing_credentials_gives_clear_error(self, monkeypatch: pytest.MonkeyPatch) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector

        for var in ("SALESFORCE_USERNAME", "SALESFORCE_PASSWORD", "SALESFORCE_ACCESS_TOKEN",
                    "SALESFORCE_INSTANCE_URL", "SALESFORCE_SECURITY_TOKEN"):
            monkeypatch.delenv(var, raising=False)
        pytest.importorskip("simple_salesforce")
        c = SalesforceConnector(soql="SELECT Id FROM Account")
        with pytest.raises(ValueError, match="credentials not found"):
            c.read()

    def test_requires_soql(self) -> None:
        from migration_lens.connectors.salesforce import SalesforceConnector

        with pytest.raises(ValueError, match="soql"):
            SalesforceConnector()

    def test_orchestrator_can_load_salesforce_from_config(self) -> None:
        from migration_lens.engine import orchestrator  # noqa: F401 — triggers registration

        assert "salesforce" in ConnectorFactory._registry
        assert "mysql" in ConnectorFactory._registry
