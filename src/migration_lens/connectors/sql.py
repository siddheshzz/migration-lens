"""
SqlConnector — reads from any SQLAlchemy-compatible database and returns a ``polars.DataFrame``.

Supports PostgreSQL, MySQL, SQLite, and any other SQLAlchemy dialect.
Uses a raw SQL query or a table name. Credentials come from environment variables only.
"""

from __future__ import annotations

import polars as pl

from migration_lens.connectors.base import ConnectorFactory


def _normalize_url(url: str) -> str:
    """Use the psycopg (v3) driver for plain ``postgres(ql)://`` URLs."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url[len(prefix):]
    return url


class SqlConnector:
    """Read records from a relational database via SQLAlchemy.

    Parameters
    ----------
    connection_string:
        SQLAlchemy connection URL. Must come from environment variables — never
        hardcoded. Examples:

        - ``sqlite:///path/to/file.db``
        - ``postgresql://user:pass@host:5432/dbname``
        - ``mysql+pymysql://user:pass@host/dbname``
    query:
        SQL query to execute. Either *query* or *table* must be provided.
    table:
        Table name to read fully. Either *query* or *table* must be provided.
    schema:
        Database schema name (optional). Used with *table* when schema is not
        included in the connection string.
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
        """Execute the query against the database and return a Polars DataFrame.

        Uses ``polars.read_database`` with the SQLAlchemy connection so no
        intermediate pandas conversion is needed.

        Returns
        -------
        pl.DataFrame
            All rows from the query result as a Polars DataFrame.

        Raises
        ------
        ImportError
            If ``sqlalchemy`` is not installed.
        """
        try:
            from sqlalchemy import create_engine, text
        except ImportError as exc:
            raise ImportError(
                "SqlConnector requires sqlalchemy. "
                "Install with: pip install 'migration-lens[sql]'"
            ) from exc

        sql = self._build_query()
        engine = create_engine(_normalize_url(self.connection_string))
        with engine.connect() as conn:
            return pl.read_database(query=sql, connection=conn)

    def schema(self) -> dict[str, pl.DataType]:
        """Return the result-set column schema by running a zero-row query.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to Polars data types.

        Raises
        ------
        ImportError
            If ``sqlalchemy`` is not installed.
        """
        try:
            from sqlalchemy import create_engine, text
        except ImportError as exc:
            raise ImportError(
                "SqlConnector requires sqlalchemy. "
                "Install with: pip install 'migration-lens[sql]'"
            ) from exc

        sql = self._build_query()
        # Limit to zero rows for schema-only inspection
        schema_sql = f"SELECT * FROM ({sql}) AS __schema_probe__ WHERE 1=0"
        engine = create_engine(_normalize_url(self.connection_string))
        with engine.connect() as conn:
            df = pl.read_database(query=schema_sql, connection=conn)
        return dict(df.schema)

    def _build_query(self) -> str:
        """Return the SQL string to execute."""
        if self.query:
            return self.query
        # table-based read
        if self.db_schema:
            return f'SELECT * FROM "{self.db_schema}"."{self.table}"'
        return f'SELECT * FROM "{self.table}"'


# Register with the factory under all supported type aliases
ConnectorFactory.register("sql", SqlConnector)
ConnectorFactory.register("postgresql", SqlConnector)
ConnectorFactory.register("mysql", SqlConnector)
ConnectorFactory.register("sqlite", SqlConnector)
