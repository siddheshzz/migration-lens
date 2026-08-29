"""
SalesforceConnector — reads records via SOQL from a Salesforce org.

Uses the ``simple-salesforce`` library (optional dependency).
Credentials must come from environment variables — never hardcoded.
"""

from __future__ import annotations

import polars as pl

from migration_lens.connectors.base import ConnectorFactory


class SalesforceConnector:
    """Execute a SOQL query against a Salesforce org and return a ``polars.DataFrame``.

    Parameters
    ----------
    username:
        Salesforce username. Must come from environment variables.
    password:
        Salesforce password + security token. Must come from environment variables.
    security_token:
        Salesforce security token. Must come from environment variables.
    soql:
        The SOQL query string (e.g. ``"SELECT Id, Name FROM Contact"``).
    domain:
        Salesforce login domain. Use ``"test"`` for sandboxes. Default ``"login"``.
    """

    def __init__(
        self,
        username: str,
        password: str,
        security_token: str,
        soql: str,
        domain: str = "login",
    ) -> None:
        self.username = username
        self.password = password
        self.security_token = security_token
        self.soql = soql
        self.domain = domain

    def read(self) -> pl.DataFrame:
        """Execute the SOQL query and return a ``polars.DataFrame``.

        Returns
        -------
        pl.DataFrame
            All records from the SOQL query result.
        """
        raise NotImplementedError(
            "SalesforceConnector.read() — implemented in Phase 5. "
            "Requires optional dependency: simple-salesforce"
        )

    def schema(self) -> dict[str, pl.DataType]:
        """Return the SOQL result column schema.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to Polars data types.
        """
        raise NotImplementedError(
            "SalesforceConnector.schema() — implemented in Phase 5."
        )


# Register with the factory
ConnectorFactory.register("salesforce", SalesforceConnector)
