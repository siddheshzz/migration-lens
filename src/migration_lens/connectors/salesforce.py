"""
SalesforceConnector — reads records via SOQL from a Salesforce org.

Uses the ``simple-salesforce`` library (optional dependency).
Credentials must come from environment variables — never hardcoded.
For queries returning > 2000 records the connector uses the Bulk API automatically.
"""

from __future__ import annotations

from typing import Any

import polars as pl

from migration_lens.connectors.base import ConnectorFactory

# Fields added by simple-salesforce that are not part of the SOQL result
_SALESFORCE_META_FIELDS = frozenset({"attributes"})


class SalesforceConnector:
    """Execute a SOQL query against a Salesforce org and return a ``polars.DataFrame``.

    Parameters
    ----------
    username:
        Salesforce username. Must come from environment variables.
    password:
        Salesforce password. Must come from environment variables.
    security_token:
        Salesforce security token. Must come from environment variables.
    soql:
        The SOQL query string (e.g. ``"SELECT Id, FirstName, Email FROM Contact"``).
    domain:
        Salesforce login domain. Use ``"test"`` for sandboxes. Default ``"login"``.
    bulk:
        If ``True``, use the Bulk API (faster for > 2000 records). Default ``False``.
        When ``False``, the connector automatically paginates query-more calls.
    """

    def __init__(
        self,
        username: str,
        password: str,
        security_token: str,
        soql: str,
        domain: str = "login",
        bulk: bool = False,
    ) -> None:
        self.username = username
        self.password = password
        self.security_token = security_token
        self.soql = soql
        self.domain = domain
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
        return Salesforce(
            username=self.username,
            password=self.password,
            security_token=self.security_token,
            domain=self.domain,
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
        return bulk_obj.query(self.soql)

    @staticmethod
    def _clean_records(records: list[dict]) -> list[dict]:
        """Remove Salesforce metadata fields (e.g. 'attributes') from each record."""
        return [
            {k: v for k, v in rec.items() if k not in _SALESFORCE_META_FIELDS}
            for rec in records
        ]

    @staticmethod
    def _to_dataframe(records: list[dict]) -> pl.DataFrame:
        if not records:
            return pl.DataFrame()
        return pl.from_dicts(records)


# Register with the factory
ConnectorFactory.register("salesforce", SalesforceConnector)
