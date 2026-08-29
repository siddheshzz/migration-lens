"""
BaseConnector — protocol that every connector must satisfy.

All connectors return ``polars.DataFrame``. The engine only depends on this
protocol; it never imports any vendor-specific connector directly.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

import polars as pl


@runtime_checkable
class BaseConnector(Protocol):
    """Protocol that all data-source connectors must implement.

    Every connector reads from its source and returns a normalized
    ``polars.DataFrame``. Column names are preserved as-is; key normalization
    happens inside the engine, not inside connectors.
    """

    def read(self) -> pl.DataFrame:
        """Read the data source and return a normalized Polars DataFrame.

        Returns
        -------
        pl.DataFrame
            All records from the data source as a Polars DataFrame.
        """
        ...

    def schema(self) -> dict[str, pl.DataType]:
        """Return the column name → Polars data-type mapping.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to their Polars data types.
        """
        ...


class ConnectorFactory:
    """Instantiates the correct :class:`BaseConnector` from a YAML ``type`` field.

    Adding a new connector requires only a new entry in :meth:`create` — the
    engine does not change.
    """

    _registry: dict[str, type] = {}

    @classmethod
    def register(cls, type_name: str, connector_cls: type) -> None:
        """Register a connector class under the given type name.

        Parameters
        ----------
        type_name:
            The YAML ``type`` string (e.g. ``"csv"``, ``"xlsx"``).
        connector_cls:
            The connector class to instantiate for that type.
        """
        cls._registry[type_name] = connector_cls

    @classmethod
    def create(cls, type_name: str, **kwargs: object) -> BaseConnector:
        """Instantiate and return the connector for *type_name*.

        Parameters
        ----------
        type_name:
            Connector type as declared in YAML (e.g. ``"csv"``).
        **kwargs:
            Forwarded to the connector's ``__init__``.

        Raises
        ------
        ValueError
            If *type_name* is not registered.
        """
        if type_name not in cls._registry:
            raise ValueError(
                f"Unknown connector type: '{type_name}'. "
                f"Registered types: {sorted(cls._registry)}"
            )
        return cls._registry[type_name](**kwargs)  # type: ignore[call-arg]
