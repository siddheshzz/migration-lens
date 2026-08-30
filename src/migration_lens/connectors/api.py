"""
RestApiConnector — fetches paginated JSON from a REST API and returns a ``polars.DataFrame``.

Supports three pagination strategies: offset-based, page-based, and cursor-based.
Uses ``httpx`` for HTTP requests (already a dev dependency).
All records across pages are concatenated into a single Polars DataFrame.
"""

from __future__ import annotations

from typing import Any

import polars as pl

from migration_lens.connectors.base import ConnectorFactory

try:
    import httpx as _httpx_module
except ImportError:  # pragma: no cover — optional at import time
    _httpx_module = None  # type: ignore[assignment]

_PAGINATION_TYPES = frozenset({"offset", "page", "cursor"})


class RestApiConnector:
    """Fetch paginated JSON records from a REST API endpoint.

    Parameters
    ----------
    url:
        Base URL of the API endpoint (e.g. ``"https://api.example.com/v2/contacts"``).
    headers:
        HTTP headers to include in every request (e.g. ``Authorization``).
    response_path:
        Dot-separated path to the list of records within the JSON response
        (e.g. ``"data.records"``). If ``None``, the root is assumed to be a list.
    pagination:
        Pagination configuration dict. Supported keys:

        - ``type``: ``"offset"``, ``"page"``, or ``"cursor"``
        - ``page_size``: records per page (default 100)
        - ``offset_param``: query-param name for offset (offset pagination)
        - ``limit_param``: query-param name for limit (offset pagination)
        - ``page_param``: query-param name for page number (page pagination)
        - ``cursor_path``: dot-path in response to next-cursor value (cursor pagination)
        - ``cursor_param``: query-param name for cursor value (cursor pagination)
        - ``max_pages``: safety limit on number of pages to fetch (default 1000)
    params:
        Additional query parameters appended to every request.
    timeout:
        HTTP request timeout in seconds. Default 30.
    """

    def __init__(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        response_path: str | None = None,
        pagination: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.url = url
        self.headers = headers or {}
        self.response_path = response_path
        self.pagination = pagination or {}
        self.params = params or {}
        self.timeout = timeout

    def read(self) -> pl.DataFrame:
        """Fetch all pages from the API and return a concatenated Polars DataFrame.

        Returns
        -------
        pl.DataFrame
            All records from all pages, concatenated into a single DataFrame.

        Raises
        ------
        ImportError
            If ``httpx`` is not installed.
        RuntimeError
            If the API returns a non-200 response.
        """
        httpx = _httpx_module
        if httpx is None:
            raise ImportError(
                "RestApiConnector requires httpx. "
                "Install with: pip install httpx"
            )

        pagination_type = self.pagination.get("type", "none")
        if pagination_type not in _PAGINATION_TYPES and pagination_type != "none":
            raise ValueError(
                f"Unknown pagination type '{pagination_type}'. "
                f"Choose from: {sorted(_PAGINATION_TYPES)}"
            )

        all_records: list[dict[str, Any]] = []
        page_size = int(self.pagination.get("page_size", 100))
        max_pages = int(self.pagination.get("max_pages", 1000))

        with httpx.Client(headers=self.headers, timeout=self.timeout) as client:
            if pagination_type == "offset":
                all_records = self._fetch_offset(client, page_size, max_pages)
            elif pagination_type == "page":
                all_records = self._fetch_page(client, page_size, max_pages)
            elif pagination_type == "cursor":
                all_records = self._fetch_cursor(client, page_size, max_pages)
            else:
                # No pagination — single request
                resp = client.get(self.url, params=self.params)
                self._raise_for_status(resp)
                all_records = self._extract_records(resp.json())

        if not all_records:
            return pl.DataFrame()

        return pl.from_dicts(all_records)

    def schema(self) -> dict[str, pl.DataType]:
        """Fetch the first page and return the column schema.

        Returns
        -------
        dict[str, pl.DataType]
            Column names mapped to Polars data types.
        """
        httpx = _httpx_module
        if httpx is None:
            raise ImportError(
                "RestApiConnector requires httpx. Install with: pip install httpx"
            )

        page_size = int(self.pagination.get("page_size", 100))
        params = dict(self.params)
        limit_param = self.pagination.get("limit_param", "limit")
        params[limit_param] = min(page_size, 1)

        with httpx.Client(headers=self.headers, timeout=self.timeout) as client:
            resp = client.get(self.url, params=params)
            self._raise_for_status(resp)
            records = self._extract_records(resp.json())

        if not records:
            return {}
        return dict(pl.from_dicts(records[:1]).schema)

    # ------------------------------------------------------------------
    # Private pagination helpers
    # ------------------------------------------------------------------

    def _fetch_offset(
        self, client: Any, page_size: int, max_pages: int
    ) -> list[dict[str, Any]]:
        offset_param = self.pagination.get("offset_param", "offset")
        limit_param = self.pagination.get("limit_param", "limit")
        all_records: list[dict[str, Any]] = []
        offset = 0

        for _ in range(max_pages):
            params = {**self.params, offset_param: offset, limit_param: page_size}
            resp = client.get(self.url, params=params)
            self._raise_for_status(resp)
            records = self._extract_records(resp.json())
            if not records:
                break
            all_records.extend(records)
            if len(records) < page_size:
                break
            offset += page_size

        return all_records

    def _fetch_page(
        self, client: Any, page_size: int, max_pages: int
    ) -> list[dict[str, Any]]:
        page_param = self.pagination.get("page_param", "page")
        limit_param = self.pagination.get("limit_param", "limit")
        all_records: list[dict[str, Any]] = []

        for page_num in range(1, max_pages + 1):
            params = {**self.params, page_param: page_num, limit_param: page_size}
            resp = client.get(self.url, params=params)
            self._raise_for_status(resp)
            records = self._extract_records(resp.json())
            if not records:
                break
            all_records.extend(records)
            if len(records) < page_size:
                break

        return all_records

    def _fetch_cursor(
        self, client: Any, page_size: int, max_pages: int
    ) -> list[dict[str, Any]]:
        cursor_path = str(self.pagination.get("cursor_path", "next_cursor"))
        cursor_param = str(self.pagination.get("cursor_param", "cursor"))
        limit_param = str(self.pagination.get("limit_param", "limit"))
        all_records: list[dict[str, Any]] = []
        cursor: str | None = None

        for _ in range(max_pages):
            params: dict[str, Any] = {**self.params, limit_param: page_size}
            if cursor:
                params[cursor_param] = cursor
            resp = client.get(self.url, params=params)
            self._raise_for_status(resp)
            body = resp.json()
            records = self._extract_records(body)
            if not records:
                break
            all_records.extend(records)
            cursor = self._extract_path(body, cursor_path)
            if not cursor:
                break

        return all_records

    def _extract_records(self, body: Any) -> list[dict[str, Any]]:
        """Navigate *response_path* and return the list of record dicts."""
        if self.response_path is None:
            return list(body) if isinstance(body, list) else []
        node = body
        for key in self.response_path.split("."):
            if not isinstance(node, dict):
                return []
            node = node.get(key)
            if node is None:
                return []
        return list(node) if isinstance(node, list) else []

    @staticmethod
    def _extract_path(body: dict[str, Any], path: str) -> Any:
        """Navigate a dot-separated path and return the value or None."""
        node: Any = body
        for key in path.split("."):
            if not isinstance(node, dict):
                return None
            node = node.get(key)
        return node

    @staticmethod
    def _raise_for_status(resp: Any) -> None:
        if resp.status_code >= 400:
            raise RuntimeError(
                f"API request failed: HTTP {resp.status_code} — {resp.text[:200]}"
            )


# Register with the factory
ConnectorFactory.register("api", RestApiConnector)
ConnectorFactory.register("rest", RestApiConnector)
