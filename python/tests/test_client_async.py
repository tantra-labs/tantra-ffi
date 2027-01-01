"""``AsyncClient`` over ``httpx.MockTransport`` and WebSocket sessions on a local server."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Awaitable, Callable
from decimal import Decimal
from typing import Any

import pytest

httpx = pytest.importorskip("httpx")
pytest.importorskip("websockets")

from tantra.client import AsyncClient, ClientError
from websockets.asyncio.server import ServerConnection, serve


def _client(handler: Callable[[Any], Any]) -> AsyncClient:
    return AsyncClient.http(
        "http://runtime.test",
        token="sekret",
        httpx_transport=httpx.MockTransport(handler),
    )


def test_envelope_unwrap_decimal_and_auth_header() -> None:
    seen: list[Any] = []

    def handler(req: Any) -> Any:
        seen.append(req)
        return httpx.Response(
            200, content=b'{"api_version":"v2","data":{"cash":"1.10","ratio":2.50}}'
        )

    async def go() -> Any:
        async with _client(handler) as c:
            return await c.funds.get_funds()

    out = asyncio.run(go())
    assert out == {"cash": "1.10", "ratio": Decimal("2.50")}
    assert isinstance(out["ratio"], Decimal)
    assert seen[0].url.path == "/api/v2/funds"
    assert seen[0].headers["authorization"] == "Bearer sekret"


def test_error_maps_to_client_error() -> None:
    def handler(req: Any) -> Any:
        return httpx.Response(
            422,
            content=b'{"error":{"code":"bad","message":"nope","context":{"reason":"r"}}}',
        )

    async def go() -> None:
        async with _client(handler) as c:
            await c.funds.get_funds()

    with pytest.raises(ClientError) as ei:
        asyncio.run(go())
    assert (ei.value.status, ei.value.code, ei.value.reason) == (422, "bad", "r")


def test_decimal_body_encoded_as_string_and_query_sent() -> None:
    seen: list[Any] = []

    def handler(req: Any) -> Any:
        seen.append(req)
        return httpx.Response(200, content=b'{"data":{}}')

    async def go() -> None:
        async with _client(handler) as c:
            await c.alerts.post_alerts(
                body={
                    "instrumentId": "NSE:X",
                    "price": Decimal("1.5"),
                    "workspaceId": "w",
                }  # type: ignore[typeddict-item]
            )
            await c.trading.get_order_events(limit=5)

    asyncio.run(go())
    assert json.loads(seen[0].content)["price"] == "1.5"
    assert seen[1].url.query == b"limit=5"


def test_unreachable_maps_to_client_error() -> None:
    def handler(req: Any) -> Any:
        raise httpx.ConnectError("boom")

    async def go() -> None:
        async with _client(handler) as c:
            await c.funds.get_funds()

    with pytest.raises(ClientError) as ei:
        asyncio.run(go())
    assert ei.value.code == "unreachable"


async def _with_server(
    body: Callable[[int], Awaitable[None]],
    headers_seen: list[str | None],
    paths: list[str],
) -> None:
    async def echo(ws: ServerConnection) -> None:
        headers_seen.append(
            ws.request.headers.get("Authorization") if ws.request else None
        )
        paths.append(ws.request.path if ws.request else "")
        await ws.send('{"type":"hello","price":12.50}')
        async for msg in ws:
            await ws.send(json.dumps({"type": "echo", "cmd": json.loads(msg)}))

    async with serve(echo, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        await body(port)


def test_stream_session_subscribe_send_iterate() -> None:
    hdrs: list[str | None] = []
    paths: list[str] = []
    got: list[dict[str, Any]] = []

    async def body(port: int) -> None:
        c = AsyncClient.http(f"http://127.0.0.1:{port}", token="tok")
        async with c.stream() as s:
            it = s.__aiter__()
            got.append(await anext(it))
            await s.subscribe("quotes", ["NSE:INFY"])
            got.append(await anext(it))
            await s.ping()
            got.append(await anext(it))
            await s.send({"op": "place_order", "order": {"qty": Decimal(3)}})
            got.append(await anext(it))
            with pytest.raises(TypeError):
                await s.send({"op": "x", "v": 1.5})
        await c.aclose()

    asyncio.run(_with_server(body, hdrs, paths))
    assert hdrs == ["Bearer tok"]
    assert paths == ["/api/v2/stream"]
    assert got[0]["price"] == Decimal("12.50") and isinstance(got[0]["price"], Decimal)
    assert got[1]["cmd"] == {
        "op": "subscribe",
        "channel": "quotes",
        "ids": ["NSE:INFY"],
    }
    assert got[2]["cmd"] == {"op": "ping"}
    assert got[3]["cmd"]["order"] == {"qty": "3"}


def test_acp_session_uses_acp_path() -> None:
    hdrs: list[str | None] = []
    paths: list[str] = []
    got: list[dict[str, Any]] = []

    async def body(port: int) -> None:
        c = AsyncClient.http(f"http://127.0.0.1:{port}")
        async with c.acp() as s:
            it = s.__aiter__()
            await anext(it)
            await s.send({"jsonrpc": "2.0", "id": 1, "method": "ping"})
            got.append(await anext(it))

    asyncio.run(_with_server(body, hdrs, paths))
    assert paths == ["/api/v2/acp"] and hdrs == [None]
    assert got[0]["cmd"]["method"] == "ping"


def test_ws_unreachable() -> None:
    async def go() -> None:
        c = AsyncClient.http("http://127.0.0.1:1")
        async with c.stream():
            pass

    with pytest.raises(ClientError) as ei:
        asyncio.run(go())
    assert ei.value.code == "unreachable"


def test_ws_handshake_rejection_maps_to_client_error() -> None:
    async def handler(ws: ServerConnection) -> None:  # never reached
        await ws.close()

    def reject(conn: ServerConnection, request: Any) -> Any:
        return conn.respond(401, "unauthorized\n")

    async def go() -> None:
        async with serve(handler, "127.0.0.1", 0, process_request=reject) as server:
            port = server.sockets[0].getsockname()[1]
            c = AsyncClient.http(f"http://127.0.0.1:{port}", token="bad")
            try:
                async with c.stream():
                    pass
            finally:
                await c.aclose()

    with pytest.raises(ClientError) as ei:
        asyncio.run(go())
    assert ei.value.code == "handshake_rejected"
    assert ei.value.status == 401


def test_ws_bad_frames_map_to_client_error() -> None:
    for payload in (b"\xff\xfe", '{"p": NaN}'):

        async def handler(ws: ServerConnection, payload: bytes | str = payload) -> None:
            await ws.send(payload)
            await ws.wait_closed()

        async def go() -> None:
            async with serve(handler, "127.0.0.1", 0) as server:
                port = server.sockets[0].getsockname()[1]
                c = AsyncClient.http(f"http://127.0.0.1:{port}")
                try:
                    async with c.stream() as s:
                        await anext(s.__aiter__())
                finally:
                    await c.aclose()

        with pytest.raises(ClientError) as ei:
            asyncio.run(go())
        assert ei.value.code == "bad_frame"
