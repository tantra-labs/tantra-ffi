"""Shared helpers for the sync and async ``/api/v2`` clients."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, Protocol
from urllib.parse import quote

__all__ = ["AsyncTransport", "no_floats", "query_value", "seg"]


class AsyncTransport(Protocol):
    """Awaitable counterpart of :class:`tantra.client.Transport`."""

    async def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, str | None] | None = None,
        body: Mapping[str, Any] | None = None,
    ) -> Any: ...

    async def aclose(self) -> None: ...


def seg(value: str) -> str:
    """Quote one URL path segment (``NSE:INFY`` -> ``NSE%3AINFY``)."""
    return quote(str(value), safe="")


def query_value(value: str | int | bool | None) -> str | None:
    """Stringify a query value; ``None`` is dropped by the transport."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def no_floats(name: str, value: object) -> None:
    """Reject ``float`` anywhere in a JSON body (Zero Floats: money crosses as strings)."""
    if isinstance(value, float):
        raise TypeError(f"{name} contains a float; use Decimal, int or str")
    if isinstance(value, Mapping):
        for k, v in value.items():
            no_floats(f"{name}.{k}", v)
    elif isinstance(value, list | tuple):
        for i, v in enumerate(value):
            no_floats(f"{name}[{i}]", v)
