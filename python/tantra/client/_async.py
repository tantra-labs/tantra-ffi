"""Async ``/api/v2`` client over ``httpx`` (``pip install 'tantra[async]'``)."""

from __future__ import annotations

import json
import os
from collections.abc import Mapping
from types import TracebackType
from typing import TYPE_CHECKING, Any
from urllib.parse import urlencode

from ._common import AsyncTransport
from ._config import RuntimeConfigError, load_runtime_endpoint
from ._http import ClientError, HttpTransport, _default
from ._resources import AsyncNamespaces
from ._ws import AcpSession, StreamSession, _Connect, ws_url

if TYPE_CHECKING:
    import httpx

__all__ = ["AsyncClient", "AsyncHttpTransport"]


class AsyncHttpTransport:
    """``httpx``-backed :class:`AsyncTransport` with the same envelope semantics as sync."""

    def __init__(
        self,
        base_url: str,
        token: str | None,
        timeout: float,
        *,
        httpx_transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        try:
            import httpx
        except ImportError:
            raise ImportError("pip install 'tantra[async]'") from None
        self._base = base_url.rstrip("/") + "/api/v2"
        self._token = token
        self._http = httpx.AsyncClient(
            timeout=timeout, follow_redirects=False, transport=httpx_transport
        )

    def __repr__(self) -> str:
        tok = "[REDACTED]" if self._token else None
        return f"AsyncHttpTransport(base={self._base!r}, token={tok!r})"

    async def aclose(self) -> None:
        await self._http.aclose()

    async def request(
        self,
        method: str,
        path: str,
        *,
        query: Mapping[str, str | None] | None = None,
        body: Mapping[str, Any] | None = None,
    ) -> Any:
        import httpx

        url = self._base + path
        if query:
            qs = urlencode({k: v for k, v in query.items() if v is not None})
            if qs:
                url += "?" + qs
        headers = {"Accept": "application/json"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        content: bytes | None = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            content = json.dumps(body, default=_default).encode("utf-8")
        try:
            resp = await self._http.request(
                method, url, headers=headers, content=content
            )
        except httpx.HTTPError as e:
            raise ClientError(
                0, "unreachable", f"cannot reach {self._base}: {e}"
            ) from None
        return HttpTransport._unwrap(resp.status_code, resp.content)


class AsyncClient(AsyncNamespaces):
    """Async client for ``/api/v2`` with per-tag namespaces and WebSocket sessions."""

    def __init__(
        self,
        transport: AsyncTransport,
        *,
        base_url: str | None = None,
        token: str | None = None,
    ) -> None:
        self._t = transport
        self._base_url = base_url
        self._token = token
        self._attach(transport)

    def __repr__(self) -> str:
        return f"AsyncClient({self._t!r})"

    @classmethod
    def http(
        cls,
        base_url: str,
        *,
        token: str | None = None,
        timeout: float = 30.0,
        httpx_transport: httpx.AsyncBaseTransport | None = None,
    ) -> AsyncClient:
        t = AsyncHttpTransport(
            base_url, token, timeout, httpx_transport=httpx_transport
        )
        return cls(t, base_url=base_url, token=token)

    @classmethod
    def from_config(
        cls, path: str | os.PathLike[str] | None = None, *, timeout: float = 30.0
    ) -> AsyncClient:
        try:
            ep = load_runtime_endpoint(path)
        except RuntimeConfigError as exc:
            raise ClientError(0, "config_error", str(exc)) from exc
        if not ep.url:
            raise ClientError(0, "not_configured", "no runtime.url in tantra.jsonc")
        return cls.http(ep.url, token=ep.token, timeout=timeout)

    async def aclose(self) -> None:
        await self._t.aclose()

    async def __aenter__(self) -> AsyncClient:  # noqa: PYI034
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    def _ws(self, path: str, cls: type[Any]) -> _Connect:
        if self._base_url is None:
            raise ClientError(0, "not_configured", "WebSocket needs AsyncClient.http()")
        return _Connect(ws_url(self._base_url, path), self._token, cls)

    def stream(self) -> _Connect:
        """``async with client.stream() as s`` yields a :class:`StreamSession`."""
        return self._ws("/stream", StreamSession)

    def acp(self) -> _Connect:
        """``async with client.acp() as s`` yields an :class:`AcpSession`."""
        return self._ws("/acp", AcpSession)
