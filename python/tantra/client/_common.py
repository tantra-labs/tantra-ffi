"""Shared helpers for the sync and async ``/api/v2`` clients."""

from __future__ import annotations

import json
from collections.abc import Mapping
from decimal import Decimal
from typing import Any, Protocol
from urllib.parse import quote

__all__ = ["AsyncTransport", "loads_json", "no_floats", "query_value", "seg"]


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
    """Quote one URL path segment (``NSE:INFY`` -> ``NSE%3AINFY``).

    Dot segments are percent-encoded too, so ``..`` cannot be normalised away by
    the HTTP stack and retarget the request at another path. Floats are refused.
    """
    if isinstance(value, float):
        raise TypeError("path segment is a float; use Decimal, int or str")
    quoted = quote(str(value), safe="")
    if quoted in {".", ".."}:
        return quoted.replace(".", "%2E")
    return quoted


def query_value(value: str | int | bool | None) -> str | None:
    """Stringify a query value; ``None`` is dropped by the transport. Floats are refused."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        raise TypeError("query value is a float; use Decimal, int or str")
    return str(value)


def _no_constant(token: str) -> Any:
    raise ValueError(f"non-finite JSON number {token} is not allowed")


def loads_json(text: str) -> Any:
    """Parse JSON with numbers as ``Decimal``; ``NaN``/``Infinity`` are rejected."""
    return json.loads(text, parse_float=Decimal, parse_constant=_no_constant)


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
