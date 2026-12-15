"""
SalesforceConnector — reads records via SOQL from a Salesforce org.

Uses the ``simple-salesforce`` library (optional dependency).
Credentials must come from environment variables — never hardcoded.
For queries returning > 2000 records the connector uses the Bulk API automatically.
"""

from __future__ import annotations

import os
from typing import Any

import polars as pl

from migration_lens.connectors.base import ConnectorFactory

# Fields added by simple-salesforce that are not part of the SOQL result
_SALESFORCE_META_FIELDS = frozenset({"attributes"})


class SalesforceConnector:
    """Execute a SOQL query against a Salesforce org and return a ``polars.DataFrame``.

    Credentials are read from environment variables when not passed explicitly,
    so YAML configs only ever contain the query::

        source:
          type: salesforce
          options:
            soql: "SELECT Id, Legacy_Id__c, Account.Legacy_Id__c FROM Contact"
            domain: test        # sandbox
            bulk: true

    Two authentication modes are supported:

    * **OAuth / session** (preferred): ``SALESFORCE_ACCESS_TOKEN`` +
      ``SALESFORCE_INSTANCE_URL`` — obtain the token via a Connected App
      (JWT bearer or web flow) outside this tool.
    * **Username + password + security token**: ``SALESFORCE_USERNAME``,
      ``SALESFORCE_PASSWORD``, ``SALESFORCE_SECURITY_TOKEN``.

    Relationship fields (``Account.Name``) are flattened into dotted column
    names, and the ``attributes`` metadata is stripped at every level.
    """

    def __init__(
        self,
        username: str | None = None,
        password: str | None = None,
        security_token: str | None = None,
        soql: str = "",
        domain: str | None = None,
        bulk: bool = False,
        instance_url: str | None = None,
        access_token: str | None = None,
    ) -> None:
        if not soql.strip():
            raise ValueError("SalesforceConnector requires a 'soql' option.")
        env = os.environ.get
        self.username = username or env("SALESFORCE_USERNAME")
        self.password = password or env("SALESFORCE_PASSWORD")
        self.security_token = security_token or env("SALESFORCE_SECURITY_TOKEN")
        self.instance_url = instance_url or env("SALESFORCE_INSTANCE_URL")
        self.access_token = access_token or env("SALESFORCE_ACCESS_TOKEN")
        self.soql = soql
        self.domain = domain or env("SALESFORCE_DOMAIN", "login")
        self.bulk = bulk

    def read(self) -> pl.DataFrame:
        """Execute the SOQL query and return a Polars DataFrame.

        For queries with > 2000 records, ``query_all`` is used to follow
        ``nextRecordsUrl`` automatically.

        Returns
        -------
        pl.DataFrame
            All records from the SOQL query result.

        Raises
        ------
        ImportError
            If ``simple-salesforce`` is not installed.
        """
        sf = self._connect()
        if self.bulk:
            records = self._query_bulk(sf)
        else:
            records = self._query_all(sf)
        return self._to_dataframe(records)

    def schema(self) -> dict[str, pl.DataType]:
        """Return the SOQL result column schema by fetching a single record.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to Polars data types.

        Raises
        ------
        ImportError
            If ``simple-salesforce`` is not installed.
        """
        sf = self._connect()
        # Fetch just one record to infer schema
        limit_soql = self.soql.rstrip().rstrip(";")
        if "LIMIT" not in limit_soql.upper():
            limit_soql = f"{limit_soql} LIMIT 1"
        result = sf.query(limit_soql)
        records = self._clean_records(result.get("records", []))
        if not records:
            return {}
        return dict(pl.from_dicts(records[:1]).schema)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _connect(self) -> Any:
        try:
            from simple_salesforce import Salesforce  # type: ignore[import]
        except ImportError as exc:
            raise ImportError(
                "SalesforceConnector requires simple-salesforce. "
                "Install with: pip install 'migration-lens[salesforce]'"
            ) from exc
        if self.access_token and self.instance_url:
            return Salesforce(instance_url=self.instance_url, session_id=self.access_token)
        if self.username and self.password:
            return Salesforce(
                username=self.username,
                password=self.password,
                security_token=self.security_token or "",
                domain=self.domain,
            )
        raise ValueError(
            "Salesforce credentials not found. Set SALESFORCE_ACCESS_TOKEN + "
            "SALESFORCE_INSTANCE_URL, or SALESFORCE_USERNAME + SALESFORCE_PASSWORD "
            "(+ SALESFORCE_SECURITY_TOKEN) in the environment."
        )

    def _query_all(self, sf: Any) -> list[dict]:
        """Use query_all to follow nextRecordsUrl automatically."""
        result = sf.query_all(self.soql)
        return self._clean_records(result.get("records", []))

    def _query_bulk(self, sf: Any) -> list[dict]:
        """Use the Bulk API for large datasets."""
        # simple-salesforce Bulk API: sf.bulk.<ObjectName>.query(soql)
        # Extract object name from SOQL for the bulk endpoint
        soql_upper = self.soql.upper()
        from_idx = soql_upper.index("FROM") + 4
        obj_name = self.soql[from_idx:].split()[0].strip()
        bulk_obj = getattr(sf.bulk, obj_name, None)
        if bulk_obj is None:
            raise ValueError(
                f"Could not resolve Bulk API endpoint for object '{obj_name}'. "
                "Ensure the object name is correct and accessible."
            )
        return self._clean_records(bulk_obj.query(self.soql))

    @staticmethod
    def _clean_records(records: list[dict]) -> list[dict]:
        """Strip ``attributes`` and flatten relationship sub-records.

        ``{"attributes": {...}, "Id": "003", "Account": {"attributes": {...},
        "Name": "Acme"}}`` becomes ``{"Id": "003", "Account.Name": "Acme"}``.
        """

        def flatten(rec: dict, prefix: str = "") -> dict:
            out: dict[str, Any] = {}
            for k, v in rec.items():
                if k in _SALESFORCE_META_FIELDS:
                    continue
                name = f"{prefix}{k}"
                if isinstance(v, dict):
                    out.update(flatten(v, f"{name}."))
                else:
                    out[name] = v
            return out

        return [flatten(rec) for rec in records]

    @staticmethod
    def _to_dataframe(records: list[dict]) -> pl.DataFrame:
        if not records:
            return pl.DataFrame()
        # Scan all rows: a lookup that is null in the first rows but populated
        # later must still produce its dotted columns.
        return pl.from_dicts(records, infer_schema_length=None)


# Register with the factory
ConnectorFactory.register("salesforce", SalesforceConnector)
