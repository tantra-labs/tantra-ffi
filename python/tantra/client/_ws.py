"""Generic WebSocket sessions for ``/api/v2/stream`` and ``/api/v2/acp`` (needs ``websockets``).

Frames are parsed to ``dict[str, Any]`` with JSON floats as ``Decimal``. The stream frame and
command schemas are not in OpenAPI yet (runtime gap 0081), so both sessions stay generic.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping
from types import TracebackType
from typing import TYPE_CHECKING, Any

from ._common import no_floats
from ._http import ClientError, _default

if TYPE_CHECKING:
    from websockets.asyncio.client import ClientConnection

__all__ = ["AcpSession", "StreamSession", "ws_url"]

MAX_FRAME_BYTES = 4 * 1024 * 1024
_MAX_QUEUE = 64
_WRITE_LIMIT = 64 * 1024


def ws_url(base_url: str, path: str) -> str:
    """``http://h:p`` + ``/stream`` -> ``ws://h:p/api/v2/stream`` (https -> wss)."""
    base = base_url.rstrip("/")
    if base.startswith("https://"):
        base = "wss://" + base[len("https://") :]
    elif base.startswith("http://"):
        base = "ws://" + base[len("http://") :]
    elif not base.startswith(("ws://", "wss://")):
        raise ClientError(0, "bad_url", f"unsupported base url scheme: {base_url!r}")
    return f"{base}/api/v2{path}"


class _Session:
    def __init__(self, ws: ClientConnection) -> None:
        self._ws = ws

    async def send(self, message: Mapping[str, Any]) -> None:
        """Send one JSON message (floats are rejected; use ``Decimal``/``str``)."""
        no_floats("message", message)
        await self._ws.send(json.dumps(message, default=_default))

    async def aclose(self) -> None:
        await self._ws.close()

    def __aiter__(self) -> AsyncIterator[dict[str, Any]]:
        return self._frames()

    async def _frames(self) -> AsyncIterator[dict[str, Any]]:
        from websockets.exceptions import ConnectionClosedError

        from ._common import loads_json

        try:
            async for raw in self._ws:
                try:
                    text = raw if isinstance(raw, str) else raw.decode("utf-8")
                    frame = loads_json(text)
                except ValueError:  # includes UnicodeDecodeError and NaN/Infinity
                    raise ClientError(0, "bad_frame", "non-JSON frame") from None
                if not isinstance(frame, dict):
                    raise ClientError(0, "bad_frame", "frame is not a JSON object")
                yield frame
        except ConnectionClosedError as e:
            raise ClientError(0, "stream_closed", str(e)) from None


class StreamSession(_Session):
    """A ``/api/v2/stream`` connection: subscribe to channels and iterate frames."""

    async def subscribe(self, channel: str, ids: list[str] | None = None) -> None:
        cmd: dict[str, Any] = {"op": "subscribe", "channel": channel}
        if ids:
            cmd["ids"] = list(ids)
        await self.send(cmd)

    async def unsubscribe(self, channel: str, ids: list[str] | None = None) -> None:
        cmd: dict[str, Any] = {"op": "unsubscribe", "channel": channel}
        if ids:
            cmd["ids"] = list(ids)
        await self.send(cmd)

    async def ping(self) -> None:
        await self.send({"op": "ping"})


class AcpSession(_Session):
    """A ``/api/v2/acp`` connection: one JSON-RPC message per text frame."""


class _Connect:
    """Async context manager that opens the socket and yields the session."""

    def __init__(
        self, url: str, token: str | None, session_cls: type[_Session]
    ) -> None:
        self._url = url
        self._token = token
        self._cls = session_cls
        self._session: _Session | None = None

    async def __aenter__(self) -> Any:
        try:
            from websockets.asyncio.client import connect
        except ImportError:
            raise ImportError("pip install 'tantra[async]'") from None
        headers = {"Authorization": f"Bearer {self._token}"} if self._token else None
        try:
            ws = await connect(
                self._url,
                additional_headers=headers,
                max_size=MAX_FRAME_BYTES,
                max_queue=_MAX_QUEUE,
                write_limit=_WRITE_LIMIT,
            )
        except OSError as e:
            raise ClientError(
                0, "unreachable", f"cannot reach {self._url}: {e}"
            ) from None
        except Exception as e:
            from websockets.exceptions import InvalidStatus, WebSocketException

            if isinstance(e, InvalidStatus):
                status = e.response.status_code
                raise ClientError(
                    status,
                    "handshake_rejected",
                    f"server rejected the upgrade: HTTP {status}",
                ) from None
            if isinstance(e, WebSocketException):
                raise ClientError(0, "handshake_failed", str(e)) from None
            raise
        self._session = self._cls(ws)
        return self._session

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._session is not None:
            await self._session.aclose()
