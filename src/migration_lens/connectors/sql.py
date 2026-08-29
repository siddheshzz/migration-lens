"""
SqlConnector — reads from any SQLAlchemy-compatible database and returns a ``polars.DataFrame``.

Supports PostgreSQL, MySQL, SQLite, and any other SQLAlchemy dialect.
Uses a raw SQL query or a table name. Credentials come from environment variables only.
"""

from __future__ import annotations

import polars as pl

from migration_lens.connectors.base import ConnectorFactory


class SqlConnector:
    """Read records from a relational database via SQLAlchemy.

    Parameters
    ----------
    connection_string:
        SQLAlchemy connection URL. Must come from environment variables — never
        hardcoded.
    query:
        SQL query to execute. Either *query* or *table* must be provided.
    table:
        Table name to read fully. Either *query* or *table* must be provided.
    schema:
        Database schema name (optional).
    """

    def __init__(
        self,
        connection_string: str,
        query: str | None = None,
        table: str | None = None,
        schema: str | None = None,
    ) -> None:
        if query is None and table is None:
            raise ValueError("Either 'query' or 'table' must be provided.")
        self.connection_string = connection_string
        self.query = query
        self.table = table
        self.db_schema = schema

    def read(self) -> pl.DataFrame:
        """Execute the query and return a ``polars.DataFrame``.

        Returns
        -------
        pl.DataFrame
            All rows from the query result.
        """
        raise NotImplementedError("SqlConnector.read() — implemented in Phase 5")

    def schema(self) -> dict[str, pl.DataType]:
        """Return the result-set column schema.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to Polars data types.
        """
        raise NotImplementedError("SqlConnector.schema() — implemented in Phase 5")


# Register with the factory
ConnectorFactory.register("sql", SqlConnector)
ConnectorFactory.register("postgresql", SqlConnector)
ConnectorFactory.register("mysql", SqlConnector)
ConnectorFactory.register("sqlite", SqlConnector)
